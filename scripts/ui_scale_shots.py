"""Chụp giao diện ở các tỉ lệ màn hình Windows (100%, 125%, 150%), không cần model.

Chạy:  QT_QPA_PLATFORM=offscreen QT_SCALE_FACTOR=1.25 python scripts/ui_scale_shots.py --tag 125
Dựng CSDL tạm có sẵn tài liệu, tóm tắt, quiz, thẻ và một câu trả lời có trích dẫn rồi chụp từng
tab ở hai giao diện. Cũng kiểm các nút bị cắt chữ (kích thước gợi ý rộng hơn nút) và in kết quả
JSON ở dòng cuối: {"scale": ..., "clipped": [...], "shots": [...]}.
"""
import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

# Console Windows mặc định cp1252 không in được tiếng Việt; luôn in UTF-8.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication, QLabel, QPushButton, QToolButton

from study_assistant.app import configure_high_dpi
from study_assistant.storage import db

SAMPLE = ROOT / "tests" / "fixtures" / "vi_sample.pdf"
QUOTE = "Ngăn xếp (stack) là một cấu trúc dữ liệu tuyến tính hoạt động theo nguyên tắc vào sau"


def pump(ms: int = 250) -> None:
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def seed(path: Path) -> None:
    conn = db.connect(path)
    nb = db.create_notebook(conn, "Cấu trúc dữ liệu")
    doc = db.add_document(conn, nb, "vi_sample", str(SAMPLE), "sha-scale", 4, "pdf")
    db.set_document_status(conn, doc, "indexed")
    db.save_brief(conn, doc, "Chương 1 giới thiệu ngăn xếp với nguyên tắc LIFO, chương 2 trình bày "
                  "hàng đợi theo nguyên tắc FIFO, chương 3 mô tả tìm kiếm nhị phân.",
                  ["Ngăn xếp hoạt động theo nguyên tắc nào?", "Hàng đợi có hai thao tác cơ bản gì?",
                   "Tìm kiếm nhị phân yêu cầu điều kiện gì để áp dụng?"])
    db.save_study_set(conn, doc, "quiz", [{
        "question": "Ngăn xếp hoạt động theo nguyên tắc nào?",
        "choices": ["Vào sau ra trước", "Vào trước ra trước", "Vào giữa ra đầu", "Ngẫu nhiên"],
        "answer": 0, "explanation": "Phần tử thêm vào cuối cùng được lấy ra đầu tiên.",
        "citation": "vào sau ra trước"}])
    db.save_study_set(conn, doc, "cards", [
        {"front": "LIFO", "back": "Vào sau ra trước", "citation": "vào sau ra trước"}])
    db.add_message(conn, nb, "user", "Ngăn xếp hoạt động theo nguyên tắc nào?", [])
    db.add_message(conn, nb, "assistant",
                   "Ngăn xếp hoạt động theo nguyên tắc **vào sau ra trước** (LIFO) [1].",
                   [{"path": str(SAMPLE), "title": "vi_sample", "page_start": 1, "page_end": 1,
                     "quote": QUOTE, "chunk_id": 1}])
    conn.close()


def clipped_widgets(window) -> list[str]:
    """Nút hoặc nhãn một dòng mà kích thước gợi ý rộng hơn khung thật: chữ có nguy cơ bị cắt."""
    bad = []
    widgets = [w for kind in (QPushButton, QToolButton, QLabel) for w in window.findChildren(kind)]
    for widget in widgets:
        if not widget.isVisible():
            continue
        if isinstance(widget, QLabel) and (widget.wordWrap() or not widget.text()):
            continue
        if widget.minimumSizeHint().width() > widget.width() + 1:
            name = widget.text() or widget.toolTip() or type(widget).__name__
            bad.append(f"{type(widget).__name__}:{name[:40]}")
    return bad


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tag", default="100")
    parser.add_argument("--out", default=str(ROOT / "docs" / "screenshots"))
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    # Plugin offscreen của Qt trên Windows không tự tìm C:\Windows\Fonts, nên rơi về font giả
    # rộng bất thường (13 px/ký tự) làm đo sai độ rộng nút. Chỉ định thư mục font hệ thống để đo
    # đúng với Segoe UI thật.
    if (
        sys.platform == "win32"
        and os.environ.get("QT_QPA_PLATFORM") == "offscreen"
        and not os.environ.get("QT_QPA_FONTDIR")
    ):
        fonts_dir = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
        if fonts_dir.is_dir():
            os.environ["QT_QPA_FONTDIR"] = str(fonts_dir)
    configure_high_dpi()
    _app = QApplication(sys.argv)
    from study_assistant.ui.main_window import MainWindow
    from study_assistant.ui.workers import BackendWorker

    class _Models:
        def release_all(self):
            pass

    path = Path(tempfile.mkdtemp(prefix="sa-scale-")) / "app.db"
    seed(path)
    worker = BackendWorker(db_path=path, models=_Models(), pipeline_factory=lambda *a: None)
    window = MainWindow(worker=worker, db_path=path, warmup=False)
    window.setFixedSize(1360, 860)
    window.show()
    shots, clipped = [], []
    try:
        pump(400)
        window.documents.setCurrentRow(0)
        window._load_saved_study()
        window._on_device("CPU")
        for theme in ("light", "dark"):
            window.apply_theme_name(theme)
            for view in ("chat", "summary", "quiz", "cards"):
                window.show_view(view)
                if view == "chat" and window.citations.count():
                    window._open_citation(window.citations.item(0))
                pump(350)
                name = f"scale-{args.tag}-{theme}-{view}.png"
                window.grab().save(str(out / name))
                shots.append(name)
                clipped += [f"{theme}/{view}/{item}" for item in clipped_widgets(window)]
    finally:
        window.close()
    scale = float(os.environ.get("QT_SCALE_FACTOR", "1"))
    from PySide6.QtGui import QGuiApplication, QImage

    policy = QGuiApplication.highDpiScaleFactorRoundingPolicy().name
    width = QImage(str(out / shots[0])).width()
    print(json.dumps({"scale": scale, "dpr": window.devicePixelRatio(), "policy": policy,
                      "png_width": width,
                      "clipped": sorted(set(clipped)), "shots": shots}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
