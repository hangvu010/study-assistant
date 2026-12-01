"""Hai giao diện sáng và tối. Chỉ đổi màu, không đổi cách app hoạt động.

Lựa chọn nằm trong QSettings để lần mở sau giữ nguyên. Mặc định là sáng.
"""
from PySide6.QtCore import QSettings

LIGHT = """
QWidget { background: #f7f4ef; color: #1c1917; }
QLineEdit, QTextEdit, QListWidget, QComboBox, QTextBrowser { background: #fffdf8; color: #1c1917; }
QPushButton { background: #efe7da; color: #1c1917; padding: 4px 8px; }
"""

DARK = """
QWidget { background: #1c1917; color: #f5f5f4; }
QLineEdit, QTextEdit, QListWidget, QComboBox, QTextBrowser { background: #292524; color: #f5f5f4; }
QPushButton { background: #44403c; color: #f5f5f4; padding: 4px 8px; }
"""


def settings() -> QSettings:
    return QSettings("study-assistant", "study-assistant")


def saved_theme() -> str:
    value = settings().value("theme", "light")
    return "dark" if value == "dark" else "light"


def apply_theme(widget, name: str) -> str:
    chosen = "dark" if name == "dark" else "light"
    widget.setStyleSheet(DARK if chosen == "dark" else LIGHT)
    settings().setValue("theme", chosen)
    return chosen
