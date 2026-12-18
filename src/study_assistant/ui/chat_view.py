"""Một khung hội thoại. Câu trả lời không hiện thêm ở ô thứ hai.

Markdown của trợ lý được Qt chuyển thành HTML rồi đặt trong bong bóng.
Câu của người dùng cũng đi qua cùng đường để ký tự `<` không phá bố cục.
"""
import re

from PySide6.QtCore import QUrl, Signal
from PySide6.QtGui import QTextDocument
from PySide6.QtWidgets import QTextBrowser

from study_assistant.ui.tokens import FONT, LIGHT, Palette
from study_assistant.ui.wrapping import wrap_text_edit

_BODY = re.compile(r"<body[^>]*>(.*)</body>", re.DOTALL | re.IGNORECASE)
_CITE_GROUP = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")
_HTML_PARTS = re.compile(r"(<[^>]+>)")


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


def linkify_citations(fragment: str, p: Palette) -> str:
    """Biến các dấu [1], [1, 2] ngoài thẻ HTML thành liên kết bấm được."""
    def _replace_group(match: re.Match) -> str:
        nums = [part.strip() for part in match.group(1).split(",") if part.strip()]
        links = [
            f"<a href='cite:{n}' style='color:{p.accent}; font-weight:600; "
            f"text-decoration:none'>[{n}]</a>"
            for n in nums
        ]
        return " ".join(links)

    parts = _HTML_PARTS.split(fragment)
    for idx in range(0, len(parts), 2):
        parts[idx] = _CITE_GROUP.sub(_replace_group, parts[idx])
    return "".join(parts)


class ChatView(QTextBrowser):
    citation_clicked = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        wrap_text_edit(self)
        # Bắt buộc tắt tự mở link để bấm cite:k không làm QTextBrowser xoá trắng nội dung.
        self.setOpenLinks(False)
        self.setOpenExternalLinks(False)
        self.anchorClicked.connect(self._on_anchor)
        self._turns: list[tuple[str, str]] = []
        self._live = ""
        self._palette: Palette = LIGHT
        self._render()

    def _on_anchor(self, url: QUrl) -> None:
        if url.scheme() != "cite":
            return
        raw = (url.path() or url.toString().removeprefix("cite:")).strip("/")
        if raw.isdigit():
            self.citation_clicked.emit(int(raw))

    def set_palette(self, palette: Palette) -> None:
        """Màu lấy từ token, nên đổi sáng/tối thì vẽ lại khung chat."""
        self._palette = palette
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
        p = self._palette
        blocks = [_bubble(role, text, p) for role, text in self._turns]
        if self._live:
            blocks.append(_bubble("assistant", self._live, p))
        if not blocks:
            self.setHtml(f"<p style='color:{p.muted}'>Chưa có câu hỏi nào trong notebook này. "
                         "Gõ câu hỏi ở ô bên dưới, hoặc bấm một câu gợi ý.</p>")
            return
        self.setHtml("".join(blocks))
        self.moveCursor(self.textCursor().MoveOperation.End)


def _bubble(role: str, text: str, p: Palette = LIGHT) -> str:
    """Câu hỏi nằm trên nền giấy đậm hơn; câu trả lời nằm trên nền trang, có vạch nhấn bên trái.

    Qt rich text chỉ hiểu một phần CSS, nên dùng bảng một ô để có nền và lề.
    """
    who = "Bạn" if role == "user" else "Trợ lý"
    bg = p.user_turn if role == "user" else p.surface
    rule = p.border if role == "user" else p.accent
    body = markdown_fragment(text)
    if role == "assistant":
        body = linkify_citations(body, p)
    return (
        f"<table width='100%' cellspacing='0' cellpadding='0' style='margin:0 0 10px 0'><tr>"
        f"<td width='3' bgcolor='{rule}'></td>"
        f"<td bgcolor='{bg}' style='padding:8px 12px; color:{p.text}'>"
        f"<div style='font-size:{FONT.caption}pt; color:{p.muted}; font-weight:600'>{who}</div>"
        f"{body}"
        f"</td></tr></table>"
    )
