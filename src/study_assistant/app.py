"""Tạo QApplication và mở cửa sổ chính."""
import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication

from study_assistant import config, crashlog
from study_assistant.ui.main_window import MainWindow


def configure_high_dpi() -> None:
    """Màn hình Windows hay để 125% hoặc 150%. Mặc định Qt làm tròn 125% xuống 100% (và 150%
    lên 200%), nên chữ, icon và khung lệch nhau. PassThrough giữ đúng tỉ lệ thật.
    Phải gọi TRƯỚC khi tạo QApplication."""
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)


def main() -> int:
    crashlog.install(config.logs_dir())
    configure_high_dpi()
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    code = app.exec()
    crashlog.note(f"Thoát bình thường, mã {code}")
    crashlog.uninstall()
    return code
