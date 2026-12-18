"""Chạy thật chế độ "Học cùng trợ lý" trong cửa sổ không màn hình và chụp từng pha. Cần model.

Chạy:  QT_QPA_PLATFORM=offscreen python scripts/tutor_shots.py [--keep 2]
Dùng CSDL tạm. Nạp PDF mẫu, bắt đầu buổi học, trả lời các câu đo bằng lựa chọn đầu tiên,
giữ --keep ý đầu trong lộ trình (cho nhanh), học, luyện (bấm "Không biết"), kết thúc.
Ảnh vào docs/screenshots/tutor-*.png; thời gian đo thật vào docs/screenshots/tutor-report.json.
"""
import argparse
import json
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

# Console Windows mặc định cp1252 không in được tiếng Việt; luôn in UTF-8.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

from PySide6.QtWidgets import QApplication
from ui_smoke import _WINDOW, pump, wait_for

from study_assistant.storage import db
from study_assistant.ui.main_window import MainWindow


def main() -> int:
    from study_assistant.app import configure_high_dpi

    configure_high_dpi()
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", default=str(ROOT / "tests" / "fixtures" / "vi_sample.pdf"))
    parser.add_argument("--out", default=str(ROOT / "docs" / "screenshots"))
    parser.add_argument("--goal", default="Hiểu ngăn xếp và hàng đợi khác nhau thế nào")
    parser.add_argument("--keep", type=int, default=2)
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    _app = QApplication.instance() or QApplication(sys.argv)
    tmp = Path(tempfile.mkdtemp(prefix="sa-tutor-shots-"))
    conn = db.connect(tmp / "app.db")
    notebook_id = db.create_notebook(conn, "Cấu trúc dữ liệu")
    conn.close()
    report: dict = {"pdf": Path(args.pdf).name, "goal": args.goal, "steps": [], "shots": []}
    window = MainWindow(db_path=tmp / "app.db", warmup=False)
    _WINDOW.append(window)
    window.setFixedSize(1360, 860)
    window.show()
    window.apply_theme_name("light")
    pane = window.tutor_pane
    tutor_ready = window.ask_worker.tutor_ready

    def shot(name: str) -> None:
        pump(300)
        window.grab().save(str(out / name))
        report["shots"].append(f"docs/screenshots/{name}" if out.name == "screenshots" else name)
        print("chụp", name, flush=True)

    def step(name: str, trigger, timeout: float = 1800):
        start = time.perf_counter()
        got = wait_for(tutor_ready, trigger, timeout)
        snap = got[0] if got else {}
        row = {"step": name, "ok": bool(got), "phase": snap.get("phase"),
               "seconds": round(time.perf_counter() - start, 1)}
        report["steps"].append(row)
        print(row, flush=True)
        if not got:
            raise RuntimeError(f"quá giờ ở bước {name}")
        pump(200)
        return snap

    try:
        window.warmup_requested.connect(window.ask_worker.warmup)
        wait_for(window.ask_worker.warmup_done, window.warmup_requested.emit, 600)
        got = wait_for(window.ingest_worker.ingest_done,
                       lambda: window.ingest_requested.emit(notebook_id, args.pdf), 600)
        report["chunks"] = (got[0] if got else {}).get("chunks")
        wait_for(window.ask_worker.brief_ready, lambda: None, 900)   # tóm tắt tự chạy sau khi nạp
        window.documents.setCurrentRow(0)
        window.show_view("tutor")
        pane.goal.setText(args.goal)
        shot("tutor-0-bat-dau.png")
        snap = step("bắt đầu (rút ý + soạn câu đo)", window.tutor_btn.click)
        report["concepts"] = [c["name"] for c in window.ask_worker._tutor.concepts]
        if snap["phase"] == "probe":
            shot("tutor-1-do.png")
            snap = step("trả lời câu đo 1", lambda: pane.choice_buttons[0].click())
            shot("tutor-2-do-ket-qua.png")
            while snap["phase"] == "probe":
                snap = step("tiếp", pane.next_btn.click)
                if snap["phase"] == "probe":
                    snap = step("trả lời câu đo", lambda: pane.choice_buttons[0].click())
        report["probe_questions"] = sum(1 for r in report["steps"] if "câu đo" in r["step"])
        if snap["phase"] == "plan":
            for index, check in enumerate(pane.plan_checks):
                check.setChecked(index < args.keep)
            shot("tutor-3-ke-hoach.png")
            snap = step("duyệt lộ trình (soạn lời giảng ý 1)", pane.confirm_btn.click)
        lessons = 0
        while snap["phase"] == "teach":
            lessons += 1
            if lessons == 1:
                shot("tutor-4-day.png")
                window.apply_theme_name("dark")
                shot("tutor-4-day-toi.png")
                window.apply_theme_name("light")
            if snap.get("question"):
                snap = step("trả lời câu kiểm tra", lambda: pane.choice_buttons[0].click())
                if lessons == 1:
                    shot("tutor-5-kiem-tra.png")
            snap = step("tiếp (ý sau hoặc giảng lại)", pane.next_btn.click)
        report["lessons_shown"] = lessons
        practice_shot = False
        while snap["phase"] == "practice":
            if not practice_shot:
                shot("tutor-6-luyen.png")
                practice_shot = True
            snap = step("luyện: Không biết", pane.unknown_btn.click)
            snap = step("tiếp", pane.next_btn.click)
        if snap["phase"] == "done":
            shot("tutor-7-ket-thuc.png")
        report["final_phase"] = snap["phase"]
        report["seconds_with_model"] = round(sum(r["seconds"] for r in report["steps"]), 1)
    finally:
        window.close()
        (out / "tutor-report.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: report[k] for k in report if k != "steps"}, ensure_ascii=False))
    return 0 if report.get("final_phase") == "done" else 1


if __name__ == "__main__":
    raise SystemExit(main())
