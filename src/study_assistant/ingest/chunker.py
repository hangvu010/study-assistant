"""Chia văn bản thành các đoạn (chunk) ~450 token, lặp lại ~60 token giữa 2 đoạn liền nhau.

VÌ SAO phải chia nhỏ: LLM chỉ nhận được vài nghìn token, không thể nhét cả quyển sách.
Ta chia sách thành đoạn nhỏ, lúc hỏi chỉ lấy 5 đoạn liên quan nhất.

VÌ SAO "theo cấu trúc": cắt ở ranh giới câu/đoạn/tiêu đề chứ không cắt giữa câu,
và khi gặp tiêu đề mục mới thì bắt đầu đoạn mới, để mỗi chunk nói về một chủ đề.

VÌ SAO có phần lặp (overlap): nếu một ý nằm vắt qua chỗ cắt, phần lặp giúp đoạn sau
vẫn còn ngữ cảnh của câu trước.

Cách làm:
  1. Bẻ mỗi trang thành "mẩu" (unit): một câu, hoặc một tiêu đề. Mẩu nhớ số trang của nó.
  2. Lần lượt bỏ mẩu vào đoạn hiện tại; đầy 450 token thì đóng đoạn, mở đoạn mới
     bắt đầu bằng ~60 token cuối của đoạn cũ.
"""
import re
from collections.abc import Callable
from dataclasses import dataclass

from study_assistant import config
from study_assistant.core.types import Chunk, Page

# Tiêu đề: tiếng Việt ("Chương 2", "Bài 3") và tiếng Anh ("Part 1", "Step 3", "Method 1").
# Nhánh đánh số (vd "1. Mở đầu", "2.3 Quicksort") yêu cầu dấu chấm và chữ cái đầu viết hoa
# để không bắt nhầm số lượng/đơn vị đo như "45 minutes" hay "8 hours".
HEADING_RE = re.compile(
    r"^(?i:chương|phần|bài|mục|chapter|part|section|step|method|unit|module|lesson|topic)\s+\w+"
    r"|^(?:\d+\.\d+(?:\.\d+)*\.?|\d+\.)\s+[A-ZÀ-ỸĐ]"
)
MIN_SECTION_TOKENS = 60  # đoạn đang có ít hơn số này thì không cắt khi gặp tiêu đề (tránh chunk vụn)
_TITLE_SMALL_WORDS = {
    "to", "of", "in", "for", "on", "with", "and", "or", "a", "an", "the", "by", "from", "as", "at", "vs",
}
_MAX_BREADCRUMB_CHARS = 80


@dataclass
class _Unit:
    text: str
    page: int
    new_paragraph: bool  # mẩu này mở đầu một đoạn văn mới -> nối bằng xuống dòng
    heading: bool
    n_tokens: int
    label: str = ""


def _is_short_title_heading(p: str) -> bool:
    if any(sep in p for sep in ("→", "=", "\t")):
        return False
    words = p.split()
    if not (2 <= len(words) <= 8) or not words[0][0].isupper():
        return False
    alpha_words = [w.strip("\"'()[]") for w in words if any(ch.isalpha() for ch in w)]
    if len(alpha_words) < 2:
        return False
    significant = [w for w in alpha_words if w.casefold() not in _TITLE_SMALL_WORDS]
    if not significant:
        significant = alpha_words
    cap_count = sum(1 for w in significant if w[0].isupper())
    return cap_count >= 2 and (cap_count / len(significant)) >= 0.75


def is_heading(paragraph: str) -> bool:
    p = paragraph.strip()
    if not p or len(p) > 100 or p.endswith((".", "?", "!", ";", ",", ":")) or p.startswith(("•", "-", "*")):
        return False
    return bool(HEADING_RE.match(p)) or (p.isupper() and len(p) > 3) or _is_short_title_heading(p)


def split_sentences(paragraph: str) -> list[str]:
    # Cắt sau dấu . ! ? … khi theo sau là khoảng trắng. Đơn giản, đủ cho văn bản giáo trình.
    return [s for s in re.split(r"(?<=[.!?…])\s+", paragraph.strip()) if s]


def _split_long(text: str, count: Callable[[str], int], limit: int) -> list[str]:
    """Câu quá dài (hiếm, ví dụ bảng bị dàn thành 1 dòng) thì cắt theo chữ cho vừa limit."""
    if count(text) <= limit:
        return [text]
    pieces, current = [], []
    for word in text.split():
        if current and count(" ".join(current + [word])) > limit:
            pieces.append(" ".join(current))
            current = []
        current.append(word)
    if current:
        pieces.append(" ".join(current))
    return pieces


def _make_units(pages: list[Page], count, size: int) -> list[_Unit]:
    units = []
    for page in pages:
        for paragraph in page.text.split("\n\n"):
            paragraph = paragraph.strip()
            if not paragraph:
                continue
            heading = is_heading(paragraph)
            sentences = [paragraph] if heading else split_sentences(paragraph)
            first = True
            for sentence in sentences:
                for piece in _split_long(sentence, count, size):
                    units.append(_Unit(piece, page.number, first, heading, count(piece), page.label))
                    first = False
    return units


def _locator(body: list[_Unit]) -> str:
    """Nhãn của phần nội dung mới. PDF không gắn nhãn nên trả về chuỗi rỗng."""
    labels = [u.label for u in body if u.label]
    if not labels:
        return ""
    if all(item.startswith("slide ") for item in labels) and labels[0] != labels[-1]:
        return f"{labels[0]}–{labels[-1].removeprefix('slide ')}"
    return labels[0]


def _join(units: list[_Unit]) -> str:
    text = ""
    for i, u in enumerate(units):
        if i > 0:
            text += "\n" if u.new_paragraph else " "
        text += u.text
    return text


def _overlap_tail(units: list[_Unit], overlap: int, count) -> list[_Unit]:
    """Lấy các câu cuối (tổng <= overlap token). Nếu câu cuối đã dài hơn overlap
    thì lấy vài chữ cuối của nó, để đoạn sau luôn có chút ngữ cảnh."""
    tail, total = [], 0
    for u in reversed(units):
        if total + u.n_tokens > overlap:
            break
        tail.insert(0, u)
        total += u.n_tokens
    if tail or not units:
        return tail
    last = units[-1]
    words = last.text.split()
    kept: list[str] = []
    while words and count(" ".join([words[-1]] + kept)) <= overlap:
        kept.insert(0, words.pop())
    if not kept:
        return []
    text = " ".join(kept)
    return [_Unit(text, last.page, False, False, count(text), last.label)]


def _clip_heading(text: str) -> str:
    clean = " ".join(text.split())
    if len(clean) <= _MAX_BREADCRUMB_CHARS:
        return clean
    return clean[: _MAX_BREADCRUMB_CHARS - 1].rstrip() + "…"


def chunk_pages(pages: list[Page], count: Callable[[str], int],
                size: int = config.CHUNK_TOKENS, overlap: int = config.CHUNK_OVERLAP) -> list[Chunk]:
    """count là hàm đếm token (thật: tokenizer e5; trong test: đếm chữ)."""
    chunks: list[Chunk] = []
    current: list[_Unit] = []   # các mẩu của đoạn đang gom
    n_overlap = 0               # bao nhiêu mẩu đầu của current là phần lặp từ đoạn trước
    tokens = 0
    active_heading = ""         # tiêu đề mục đang hiệu lực ở thời điểm hiện tại
    chunk_heading = ""          # tiêu đề cần gắn nhãn [Mục] cho chunk tiếp diễn
    prefix_tokens = 0

    def refresh_prefix():
        nonlocal chunk_heading, prefix_tokens
        if not active_heading or any(u.heading for u in current):
            chunk_heading, prefix_tokens = "", 0
            return
        candidate = f"[{active_heading}]\n"
        cand_tokens = count(candidate)
        if cand_tokens > 0 and cand_tokens < max(1, size // 3):
            chunk_heading, prefix_tokens = candidate, cand_tokens
        else:
            chunk_heading, prefix_tokens = "", 0

    def close(keep_overlap: bool):
        nonlocal current, n_overlap, tokens, chunk_heading, prefix_tokens
        if len(current) > n_overlap:  # chỉ lưu nếu có nội dung mới, không chỉ toàn phần lặp
            joined = _join(current)
            text = f"{chunk_heading}{joined}" if chunk_heading else joined
            text_tokens = count(text)
            if chunk_heading and text_tokens > size:
                text = joined
                text_tokens = count(text)
            # Phần gối đứng ở đầu current. Nếu lấy min() trên cả đoạn, page_start
            # bị kéo về trang của phần gối dù nội dung mới đã sang trang sau.
            body = current[n_overlap:]
            body_pages = [u.page for u in body]
            chunks.append(Chunk(
                text, min(body_pages), max(u.page for u in current), text_tokens, _locator(body),
            ))
        current = _overlap_tail(current, overlap, count) if keep_overlap else []
        n_overlap = len(current)
        tokens = sum(u.n_tokens for u in current)
        refresh_prefix()

    for unit in _make_units(pages, count, size):
        # Gặp tiêu đề mới và đoạn hiện tại đã đủ dài -> đóng đoạn, không lặp sang mục mới.
        if unit.heading and tokens - sum(u.n_tokens for u in current[:n_overlap]) >= MIN_SECTION_TOKENS:
            close(keep_overlap=False)
        if prefix_tokens + tokens + unit.n_tokens > size:
            close(keep_overlap=True)
            if prefix_tokens + tokens + unit.n_tokens > size:
                if tokens + unit.n_tokens <= size:
                    # Chỉ bị tràn vì nhãn breadcrumb -> bỏ nhãn ở chunk này thay vì mất overlap.
                    chunk_heading, prefix_tokens = "", 0
                else:  # phần lặp + câu mới vẫn quá dài -> bỏ phần lặp
                    current, n_overlap, tokens = [], 0, 0
                    refresh_prefix()
                    if prefix_tokens + unit.n_tokens > size:
                        chunk_heading, prefix_tokens = "", 0
        if unit.heading:
            active_heading = _clip_heading(unit.text)
            if len(current) == n_overlap and not current:
                chunk_heading, prefix_tokens = "", 0
        elif not current and not chunk_heading:
            refresh_prefix()
            if prefix_tokens + unit.n_tokens > size:
                chunk_heading, prefix_tokens = "", 0
        current.append(unit)
        tokens += unit.n_tokens
    close(keep_overlap=False)
    return chunks
