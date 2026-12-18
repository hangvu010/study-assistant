"""Chạy thử giao diện thật, không màn hình, rồi chụp ảnh các luồng chính.

Chạy:  QT_QPA_PLATFORM=offscreen python scripts/ui_smoke.py
Cần model thật trong models/ (giống `pytest -m model`). Dùng CSDL tạm, không đụng dữ liệu
của bạn. Ảnh lưu vào docs/screenshots/. Cuối cùng in thời gian đo được thật, không ước lượng.

Các bước: nạp PDF mẫu -> tóm tắt và câu gợi ý -> hỏi (chụp lúc đang hiện chữ và lúc xong)
-> bấm trích dẫn (tô vàng trong PDF) -> quiz -> flashcard -> đổi giao diện sáng/tối.
"""
import argparse
import json
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

# Console Windows mặc định cp1252 không in được tiếng Việt; luôn in UTF-8.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication

from study_assistant.storage import db
from study_assistant.ui.main_window import MainWindow

QUESTION = "Ngăn xếp hoạt động theo nguyên tắc nào?"


def wait_for(signal, trigger, timeout_s: float):
    """Nối signal trước, rồi mới bấm. Trả về tham số signal, hoặc None nếu quá giờ."""
    loop = QEventLoop()
    box = {}

    def done(*args):
        box["args"] = args
        loop.quit()

    signal.connect(done)
    QTimer.singleShot(int(timeout_s * 1000), loop.quit)
    trigger()
    if "args" not in box:
        loop.exec()
    signal.disconnect(done)
    return box.get("args")


def _rel(path: Path) -> str:
    try:
        return str(Path(path).resolve().relative_to(ROOT))
    except ValueError:
        return str(path)


def pump(ms: int = 300) -> None:
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def _main() -> int:
    import faulthandler

    # Crash nặng (segfault, abort) vẫn để lại dấu vết thay vì thoát im lặng.
    faulthandler.enable()
    from study_assistant import crashlog
    from study_assistant.app import configure_high_dpi

    configure_high_dpi()
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", default=str(ROOT / "tests" / "fixtures" / "vi_sample.pdf"))
    parser.add_argument("--out", default=str(ROOT / "docs" / "screenshots"))
    parser.add_argument("--question", default=QUESTION)
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    _app = QApplication.instance() or QApplication(sys.argv)  # giữ tham chiếu suốt lần chạy
    tmp = Path(tempfile.mkdtemp(prefix="sa-smoke-"))
    crash_log = crashlog.install(tmp / "logs")
    conn = db.connect(tmp / "app.db")
    notebook_id = db.create_notebook(conn, "Cấu trúc dữ liệu")
    conn.close()

    report: dict = {"pdf": Path(args.pdf).name, "steps": {}, "shots": []}

    def shot(name: str, view: str | None = None) -> None:
        if view and hasattr(window, "show_view"):
            window.show_view(view)
        pump(250)
        path = out / name
        window.grab().save(str(path))
        report["shots"].append(_rel(path))

    def step(name: str, start: float, ok: bool, **extra) -> None:
        report["steps"][name] = {"ok": ok, "seconds": round(time.perf_counter() - start, 1), **extra}
        print(f"[{'OK' if ok else 'LỖI'}] {name}: {report['steps'][name]}", flush=True)

    t = time.perf_counter()
    window = MainWindow(db_path=tmp / "app.db", warmup=False)
    _WINDOW.append(window)
    window.setFixedSize(1360, 860)  # nền offscreen nhỏ hơn cửa sổ, cố định để ảnh đủ rộng
    window.show()
    if hasattr(window, "apply_theme_name"):
        window.apply_theme_name("light")
    pump(300)
    shot("00-trong.png")
    # Phải đi qua signal để warmup chạy trên luồng hỏi, đúng như app thật. Gọi thẳng
    # window.ask_worker.warmup() sẽ nạp và chạy llama.cpp trên luồng chính, rồi các câu hỏi sau
    # lại chạy ở luồng khác: khác hẳn app thật và là nghi phạm của vụ thoát im lặng 06/12.
    window.warmup_requested.connect(window.ask_worker.warmup)
    got = wait_for(window.ask_worker.warmup_done, window.warmup_requested.emit, 600)
    step("khởi động model", t, got is not None, message=got[0] if got else "")

    t = time.perf_counter()
    loading = {"shot": False}

    def on_progress(_pct, _msg):
        if not loading["shot"]:
            loading["shot"] = True
            window.grab().save(str(out / "00-dang-nap.png"))
            report["shots"].append(_rel(out / "00-dang-nap.png"))

    window.ingest_worker.progress.connect(on_progress)
    starter = getattr(window, "start_ingest", None) or (
        lambda path: window.ingest_requested.emit(notebook_id, path))
    got = wait_for(window.ingest_worker.ingest_done, lambda: starter(args.pdf), 600)
    result = got[0] if got else {}
    step("nạp PDF", t, bool(result.get("chunks")), chunks=result.get("chunks"))
    # _on_ingest_done tự xin tóm tắt. Đợi brief_ready.
    t = time.perf_counter()
    got = wait_for(window.ask_worker.brief_ready, lambda: None, 600)
    brief = got[0] if got else {}
    step("tóm tắt + 3 câu gợi ý", t, bool(brief.get("summary")),
         n_questions=len(brief.get("questions") or []))
    shot("01-tom-tat.png", "summary")

    t = time.perf_counter()
    window.show_view("chat") if hasattr(window, "show_view") else None
    seen = {"n": 0, "shot": False}

    def on_token(_text):
        seen["n"] += 1
        if seen["n"] == 8 and not seen["shot"]:
            seen["shot"] = True
            window.grab().save(str(out / "02-dang-tra-loi.png"))
            report["shots"].append(_rel(out / "02-dang-tra-loi.png"))

    window.ask_worker.token.connect(on_token)
    window.question.setText(args.question)
    got = wait_for(window.ask_worker.answer_ready, window._ask, 900)
    answer = got[0] if got else None
    step("hỏi đáp (streaming)", t, answer is not None and seen["n"] > 0,
         tokens_streamed=seen["n"], refused=bool(answer and answer.refused),
         citations=len(answer.citations) if answer else 0,
         first_token_ms=answer.stats.get("first_token_ms") if answer else None,
         total_ms=answer.stats.get("total_ms") if answer else None)
    shot("03-tra-loi.png", "chat")

    t = time.perf_counter()
    ok = window.citations.count() > 0
    if ok:
        window.citations.setCurrentRow(0)
        window._open_citation(window.citations.item(0))
        pump(800)
    step("bấm trích dẫn", t, ok, citations=window.citations.count())
    shot("04-trich-dan.png")

    window.documents.setCurrentRow(0)
    t = time.perf_counter()
    got = wait_for(window.ask_worker.quiz_ready, window.quiz_btn.click, 900)
    items = got[0] if got else []
    step("tạo quiz", t, bool(items), n_items=len(items or []))
    if items:
        pump(200)
        window.study_pane.choice_buttons[0].click() if hasattr(window.study_pane,
                                                              "choice_buttons") else None
    shot("05-quiz.png", "quiz")

    t = time.perf_counter()
    got = wait_for(window.ask_worker.cards_ready, window.cards_btn.click, 900)
    cards = got[0] if got else []
    step("tạo flashcard", t, bool(cards), n_cards=len(cards or []))
    if cards and hasattr(window, "cards_pane"):
        window.cards_pane.flip_btn.click()
    elif cards:
        window.study_pane.flip_btn.click()
    shot("06-flashcard.png", "cards")

    t = time.perf_counter()
    before = window._theme
    window.theme_btn.click()
    step("đổi sáng/tối", t, window._theme != before, theme=window._theme)
    shot("07-giao-dien-toi.png", "chat")
    shot("08-toi-quiz.png", "quiz")
    window.theme_btn.click()
    if hasattr(window, "show_view"):
        shot("09-hoc-cung-tro-ly.png", "tutor")
        window.panel_btn.click()
        shot("10-an-panel-nguon.png", "chat")
        window.panel_btn.click()

    (out / "smoke-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    window.close()
    crashlog.uninstall()
    clean_exit = "Kết thúc bình thường" in crash_log.read_text(encoding="utf-8")
    print("crash.log ghi nhận thoát bình thường:", clean_exit)
    failed = [name for name, s in report["steps"].items() if not s["ok"]]
    print("Ảnh:", ", ".join(report["shots"]))
    print("Bước lỗi:", ", ".join(failed) if failed else "không có")
    return 1 if failed else 0


def main() -> int:
    """Luôn đóng cửa sổ khi thoát, kể cả khi một bước ném lỗi.

    Nguyên nhân thoát im lặng (06/12/2026): một bước lỗi làm hàm thoát khi hai QThread của
    cửa sổ còn chạy. Qt in "QThread: Destroyed while thread is still running" rồi abort
    (mã 134), traceback bị chôn dưới đống log. closeEvent của cửa sổ dừng luồng đúng thứ tự.
    """
    try:
        return _main()
    finally:
        for window in _WINDOW:
            window.close()
        _WINDOW.clear()


_WINDOW: list = []

if __name__ == "__main__":
    raise SystemExit(main())
