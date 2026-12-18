"""Chụp các phần mới của C3 bằng cửa sổ thật và model giả (không cần llama.cpp).

Dùng khi máy box đang bận, không đủ RAM để nạp Qwen. Cùng đường đi giao diện với
tests/ui/test_tutor_pane.py. Số đo thời gian ở đây không phải thời gian model thật.

Chạy:  QT_QPA_PLATFORM=offscreen python scripts/tutor_c3_ui_shots.py
Ảnh: docs/screenshots/tutor-c3-*.png; báo cáo: tutor-c3-ui-report.json.
Đo với model thật: scripts/tutor_c3_shots.py (khi máy rảnh, khoảng vài phút đến hơn 10 phút).
"""
import json
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

# Console Windows mặc định cp1252 không in được tiếng Việt; luôn in UTF-8.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

from fake_tutor_llm import FakeTutorLLM, seed_document
from PySide6.QtCore import Signal, Slot
from PySide6.QtWidgets import QApplication
from ui_smoke import _WINDOW, pump, wait_for

from study_assistant.storage import db
from study_assistant.ui.main_window import MainWindow
from study_assistant.ui.workers import AskWorker

THOUGHT = "Tôi nghĩ ngăn xếp lấy phần tử vào đầu tiên ra trước, giống hàng đợi"


class FakeModels:
    def release_all(self):
        pass

    def loaded(self):
        return []


class TutorShotWorker(AskWorker):
    ingest_done = Signal(dict)

    @Slot(int, str)
    def ingest(self, notebook_id, path):
        pass

    def shutdown(self):
        pass


def main() -> int:
    from study_assistant.app import configure_high_dpi

    configure_high_dpi()
    out = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "docs" / "screenshots")
    out.mkdir(parents=True, exist_ok=True)
    _app = QApplication.instance() or QApplication(sys.argv)
    tmp = Path(tempfile.mkdtemp(prefix="sa-tutor-c3-ui-"))
    conn = db.connect(tmp / "app.db")
    seed_document(conn)
    conn.close()

    delay = {"explain": False}
    gate = threading.Event()

    def on_call(_n, kind):
        if kind == "explain" and delay["explain"]:
            gate.set()
            time.sleep(2.5)

    llm = FakeTutorLLM(on_call=on_call)
    report: dict = {"mode": "fake_llm", "thought": THOUGHT, "steps": [], "shots": []}
    holder: dict = {}

    def open_window():
        worker = TutorShotWorker(db_path=tmp / "app.db", models=FakeModels(),
                                 tutor_complete=llm)
        window = MainWindow(worker=worker, db_path=tmp / "app.db", warmup=False)
        _WINDOW.append(window)
        window.setFixedSize(1360, 860)
        window.show()
        window.apply_theme_name("light")
        window._refresh_documents()
        window.documents.setCurrentRow(0)
        window.show_view("tutor")
        holder["w"] = window
        pump(200)
        return window

    def shot(name: str) -> None:
        pump(200)
        holder["w"].grab().save(str(out / name))
        report["shots"].append(f"docs/screenshots/{name}")
        print("chụp", name, flush=True)

    def step(name: str, trigger, timeout: float = 15):
        window = holder["w"]
        start = time.perf_counter()
        got = wait_for(window.ask_worker.tutor_ready, trigger, timeout)
        snap = got[0] if got else {}
        row = {"step": name, "ok": bool(got), "phase": snap.get("phase"),
               "seconds": round(time.perf_counter() - start, 3)}
        report["steps"].append(row)
        print(row, flush=True)
        if not got:
            raise RuntimeError(f"quá giờ ở bước {name}")
        pump(150)
        return snap

    window = open_window()
    pane = window.tutor_pane
    try:
        pane.goal.setText("Hiểu ngăn xếp và hàng đợi khác nhau thế nào")
        snap = step("bắt đầu", window.tutor_btn.click)
        while snap["phase"] == "probe":
            snap = step("trả lời câu đo", lambda: pane.choice_buttons[0].click())
            snap = step("tiếp", pane.next_btn.click)
        snap = step("duyệt lộ trình", pane.confirm_btn.click)
        report["lesson_1"] = snap["lesson"]["name"]
        pane.thought.setPlainText(THOUGHT)
        pump(150)
        shot("tutor-c3-1-nghi-thanh-loi.png")
        tutor = window.ask_worker._tutor
        wrong = (tutor.questions[tutor.index]["answer"] + 1) % 4
        snap = step("trả lời sai (kèm nghĩ thành lời)",
                    lambda: pane.choice_buttons[wrong].click())
        before = {k: snap[k] for k in ("phase", "step", "feedback", "lesson", "question")}

        delay["explain"] = True
        gate.clear()

        def next_then_cancel():
            pane.next_btn.click()
            # Chờ model giả bắt đầu "soạn" (sleep trong on_call) rồi chụp nút Hủy.
            deadline = time.time() + 5
            while not gate.is_set() and time.time() < deadline:
                pump(50)
            report["cancel_button_visible_while_loading"] = (
                window.tutor_cancel_btn.isVisibleTo(window))
            shot("tutor-c3-2-dang-soan-co-nut-huy.png")
            window.tutor_cancel_btn.click()

        t0 = time.perf_counter()
        snap = step("Tiếp rồi Hủy", next_then_cancel, timeout=15)
        report["cancel_seconds_after_click"] = round(time.perf_counter() - t0, 3)
        report["cancel_restored_exact_state"] = (
            {k: snap[k] for k in before} == before)
        report["cancel_notice"] = snap.get("notice")
        shot("tutor-c3-3-sau-khi-huy.png")
        delay["explain"] = False

        window.close()
        window = open_window()
        pane = window.tutor_pane
        pump(300)
        report["resume_button_visible"] = pane.resume_btn.isVisibleTo(pane)
        report["resume_hint"] = pane.start_hint.text()
        shot("tutor-c3-4-tiep-tuc-buoi-hoc.png")
        snap = step("Tiếp tục buổi học (không gọi model)", pane.resume_btn.click)
        report["resume_restored_exact_state"] = (
            {k: snap[k] for k in before} == before)
        shot("tutor-c3-5-da-khoi-phuc.png")
        snap = step("Tiếp: giảng lại nhắm vào chỗ hiểu sai", pane.next_btn.click)
        lesson = snap.get("lesson") or {}
        report["reexplanation"] = {
            "retry": lesson.get("retry"),
            "targeted": lesson.get("targeted"),
            "explanation": lesson.get("explanation"),
            "citation": lesson.get("citation"),
        }
        shot("tutor-c3-6-giang-lai-nham-cho-sai.png")
        report["seconds_total"] = round(sum(r["seconds"] for r in report["steps"]), 3)
    finally:
        holder["w"].close()
        (out / "tutor-c3-ui-report.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "steps"},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
