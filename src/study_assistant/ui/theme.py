"""Hai giao diện sáng và tối, sinh từ token (ui/tokens.py) qua ui/qss.py.

Lựa chọn nằm trong QSettings để lần mở sau giữ nguyên. Mặc định là sáng.
Xem docs/adr/0003-giao-dien-qss-thuan.md vì sao dùng QSS thuần.
"""
from PySide6.QtCore import QSettings

from study_assistant.ui.qss import build_qss
from study_assistant.ui.tokens import DARK as DARK_PALETTE
from study_assistant.ui.tokens import LIGHT as LIGHT_PALETTE
from study_assistant.ui.tokens import palette

LIGHT = build_qss(LIGHT_PALETTE)
DARK = build_qss(DARK_PALETTE)


def settings() -> QSettings:
    return QSettings("study-assistant", "study-assistant")


def saved_theme() -> str:
    value = settings().value("theme", "light")
    return "dark" if value == "dark" else "light"


def apply_theme(widget, name: str) -> str:
    chosen = "dark" if name == "dark" else "light"
    widget.setStyleSheet(DARK if chosen == "dark" else LIGHT)
    settings().setValue("theme", chosen)
    hook = getattr(widget, "on_palette_changed", None)
    if callable(hook):
        hook(palette(chosen))
    return chosen
