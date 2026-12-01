"""Một khung hội thoại. Câu trả lời không hiện thêm ở ô thứ hai.

Markdown của trợ lý được Qt chuyển thành HTML rồi đặt trong bong bóng.
Câu của người dùng cũng đi qua cùng đường để ký tự `<` không phá bố cục.
"""
import re

from PySide6.QtGui import QTextDocument
from PySide6.QtWidgets import QTextBrowser

from study_assistant.ui.wrapping import wrap_text_edit

_BODY = re.compile(r"<body[^>]*>(.*)</body>", re.DOTALL | re.IGNORECASE)


def timing_line(stats: dict | None) -> str:
    """Dòng thời gian dưới câu trả lời. Thiếu số thì bỏ phần đó, không điền 0 giả."""
    if not stats:
        return ""
    bits = []
    if stats.get("first_token_ms") is not None:
        bits.append(f"token đầu {stats['first_token_ms'] / 1000:.1f}s")
    if stats.get("total_ms") is not None:
        bits.append(f"tổng {stats['total_ms'] / 1000:.1f}s")
    return " · ".join(bits)


def markdown_fragment(text: str) -> str:
    document = QTextDocument()
    document.setMarkdown(text or "")
    html = document.toHtml()
    found = _BODY.search(html)
    return found.group(1) if found else html


class ChatView(QTextBrowser):
    def __init__(self, parent=None):
        super().__init__(parent)
        wrap_text_edit(self)
        self.setOpenExternalLinks(False)
        self._turns: list[tuple[str, str]] = []
        self._live = ""
        self._render()

    def load_rows(self, rows) -> None:
        self._turns = [(row["role"], row["content"]) for row in rows]
        self._live = ""
        self._render()

    def begin_user(self, question: str) -> None:
        self._turns.append(("user", question))
        self._live = ""
        self._render()

    def append_token(self, token: str) -> None:
        self._live += token
        self._render()

    def finish_assistant(self, text: str) -> None:
        self._turns.append(("assistant", text))
        self._live = ""
        self._render()

    def add_footer(self, line: str) -> None:
        if not line or not self._turns or self._turns[-1][0] != "assistant":
            return
        role, text = self._turns[-1]
        if line in text:
            return
        self._turns[-1] = (role, text + "\n\n*" + line + "*")
        self._render()

    def _render(self) -> None:
        blocks = [_bubble(role, text) for role, text in self._turns]
        if self._live:
            blocks.append(_bubble("assistant", self._live))
        if not blocks:
            self.setHtml("<p style='color:#666'>Hỏi một câu về tài liệu đã nạp.</p>")
            return
        self.setHtml("".join(blocks))
        self.moveCursor(self.textCursor().MoveOperation.End)


def _bubble(role: str, text: str) -> str:
    who = "Bạn" if role == "user" else "Trợ lý"
    color = "#dbe7ff" if role == "user" else "#f3f4f6"
    align = "right" if role == "user" else "left"
    return (
        f"<div align='{align}' style='margin:6px 0'>"
        f"<div style='display:inline-block; background:{color}; border-radius:10px; "
        f"padding:8px 10px; max-width:92%'>"
        f"<div style='font-size:12px; color:#444'>{who}</div>"
        f"{markdown_fragment(text)}"
        f"</div></div>"
    )
