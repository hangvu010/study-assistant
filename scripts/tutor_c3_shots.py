"""Chạy thật các phần mới của C3 (model thật, giao diện thật, không màn hình) và chụp ảnh.

Chạy:  QT_QPA_PLATFORM=offscreen python scripts/tutor_c3_shots.py
Kịch bản: bắt đầu -> đo -> duyệt lộ trình -> pha Dạy: gõ "nghĩ thành lời" rồi trả lời sai
-> bấm Tiếp và bấm Hủy giữa lúc model soạn lời giảng lại (quay về đúng chỗ) -> đóng cửa sổ
-> mở lại -> Tiếp tục buổi học (khôi phục đúng câu đang chờ) -> Tiếp để giảng lại có nhắm vào
chỗ hiểu sai. Ảnh vào docs/screenshots/tutor-c3-*.png; số đo thật vào tutor-c3-report.json.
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

THOUGHT = "Tôi nghĩ ngăn xếp lấy phần tử vào đầu tiên ra trước, giống hàng đợi"


def main() -> int:
    from study_assistant.app import configure_high_dpi

    configure_high_dpi()
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", default=str(ROOT / "tests" / "fixtures" / "vi_sample.pdf"))
    parser.add_argument("--out", default=str(ROOT / "docs" / "screenshots"))
    parser.add_argument("--goal", default="Hiểu ngăn xếp và hàng đợi khác nhau thế nào")
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    _app = QApplication.instance() or QApplication(sys.argv)
    tmp = Path(tempfile.mkdtemp(prefix="sa-tutor-c3-"))
    conn = db.connect(tmp / "app.db")
    notebook_id = db.create_notebook(conn, "Cấu trúc dữ liệu")
    conn.close()
    report: dict = {"pdf": Path(args.pdf).name, "thought": THOUGHT, "steps": [], "shots": []}
    holder: dict = {}

    def open_window():
        window = MainWindow(db_path=tmp / "app.db", warmup=False)
        _WINDOW.append(window)
        window.setFixedSize(1360, 860)
        window.show()
        window.apply_theme_name("light")
        holder["w"] = window
        return window

    def shot(name: str) -> None:
        pump(300)
        holder["w"].grab().save(str(out / name))
        report["shots"].append(f"docs/screenshots/{name}")
        print("chụp", name, flush=True)

    def step(name: str, trigger, timeout: float = 1800):
        window = holder["w"]
        start = time.perf_counter()
        got = wait_for(window.ask_worker.tutor_ready, trigger, timeout)
        snap = got[0] if got else {}
        row = {"step": name, "ok": bool(got), "phase": snap.get("phase"),
               "seconds": round(time.perf_counter() - start, 1)}
        report["steps"].append(row)
        print(row, flush=True)
        if not got:
            raise RuntimeError(f"quá giờ ở bước {name}")
        pump(200)
        return snap

    window = open_window()
    pane = window.tutor_pane
    try:
        window.warmup_requested.connect(window.ask_worker.warmup)
        wait_for(window.ask_worker.warmup_done, window.warmup_requested.emit, 600)
        got = wait_for(window.ingest_worker.ingest_done,
                       lambda: window.ingest_requested.emit(notebook_id, args.pdf), 600)
        report["chunks"] = (got[0] if got else {}).get("chunks")
        wait_for(window.ask_worker.brief_ready, lambda: None, 900)
        window.documents.setCurrentRow(0)
        window.show_view("tutor")
        pane.goal.setText(args.goal)
        snap = step("bắt đầu", window.tutor_btn.click)
        while snap["phase"] == "probe":
            snap = step("trả lời câu đo", lambda: pane.choice_buttons[0].click())
            snap = step("tiếp", pane.next_btn.click)
        snap = step("duyệt lộ trình", pane.confirm_btn.click)
        report["lesson_1"] = snap["lesson"]["name"]
        # Ô nghĩ thành lời: gõ rồi chụp trước khi trả lời.
        pane.thought.setPlainText(THOUGHT)
        shot("tutor-c3-1-nghi-thanh-loi.png")
        tutor = window.ask_worker._tutor
        wrong = (tutor.questions[tutor.index]["answer"] + 1) % 4
        snap = step("trả lời sai (kèm nghĩ thành lời)", lambda: pane.choice_buttons[wrong].click())
        # Bấm Tiếp rồi Hủy giữa lúc model soạn lời giảng lại.
        before = {k: snap[k] for k in ("phase", "step", "feedback", "lesson", "question")}

        def next_then_cancel():
            pane.next_btn.click()
            pump(1500)                         # model đã bắt đầu soạn
            report["cancel_button_visible_while_loading"] = window.tutor_cancel_btn.isVisibleTo(window)
            shot("tutor-c3-2-dang-soan-co-nut-huy.png")
            window.tutor_cancel_btn.click()

        t0 = time.perf_counter()
        snap = step("Tiếp rồi Hủy", next_then_cancel)
        report["cancel_seconds_after_click"] = round(time.perf_counter() - t0, 1)
        report["cancel_restored_exact_state"] = {k: snap[k] for k in before} == before
        report["cancel_notice"] = snap["notice"]
        shot("tutor-c3-3-sau-khi-huy.png")
        # Đóng app, mở lại.
        window.close()
        window = open_window()
        pane = window.tutor_pane
        window.documents.setCurrentRow(0)
        window.show_view("tutor")
        pump(500)
        report["resume_button_visible"] = pane.resume_btn.isVisibleTo(pane)
        report["resume_hint"] = pane.start_hint.text()
        shot("tutor-c3-4-tiep-tuc-buoi-hoc.png")
        snap = step("Tiếp tục buổi học (không gọi model)", pane.resume_btn.click)
        report["resume_restored_exact_state"] = {k: snap[k] for k in before} == before
        shot("tutor-c3-5-da-khoi-phuc.png")
        snap = step("Tiếp: giảng lại nhắm vào chỗ hiểu sai", pane.next_btn.click)
        report["reexplanation"] = {"retry": snap["lesson"]["retry"],
                                   "targeted": snap["lesson"].get("targeted"),
                                   "explanation": snap["lesson"]["explanation"],
                                   "citation": snap["lesson"]["citation"]}
        shot("tutor-c3-6-giang-lai-nham-cho-sai.png")
        report["seconds_with_model"] = round(sum(r["seconds"] for r in report["steps"]), 1)
    finally:
        holder["w"].close()
        (out / "tutor-c3-report.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "steps"}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
