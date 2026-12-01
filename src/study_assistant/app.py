"""Tạo QApplication và mở cửa sổ chính."""
import sys

from PySide6.QtWidgets import QApplication

from study_assistant.ui.main_window import MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    return app.exec()
