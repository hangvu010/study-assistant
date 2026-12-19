"""Làm sạch chữ sau khi trích từ PDF.

VÌ SAO cần NFC: chữ "ệ" có thể được lưu bằng 1 ký tự, hoặc bằng "e" + dấu mũ + dấu nặng
(3 ký tự). Mắt nhìn giống hệt nhưng máy coi là khác nhau -> tìm "kiểm" không ra "kiểm".
NFC ép tất cả về dạng 1 ký tự.
"""
import re
import unicodedata
from collections import Counter

from study_assistant.core.types import Page

_VI_DIACRITIC_DIGIT_RE = re.compile(r"([À-ỹĐđ])(\d)")
_LABEL_DIGIT_RE = re.compile(
    r"\b(bài|mục|chương|phần|hình|bảng|trang|câu|ví\s+dụ)(\d+)\b",
    re.IGNORECASE,
)


def normalize_text(text: str) -> str:
    text = unicodedata.normalize("NFC", text)
    text = _VI_DIACRITIC_DIGIT_RE.sub(r"\1 \2", text)
    text = _LABEL_DIGIT_RE.sub(r"\1 \2", text)
    text = re.sub(r"[ \t\u00a0]+", " ", text)   # nhiều dấu cách liền nhau -> 1 dấu cách
    text = re.sub(r"\n{3,}", "\n\n", text)       # nhiều dòng trống -> 1 dòng trống
    return text.strip()


def _key(paragraph: str) -> str:
    # Bỏ chữ số để "Trang 1", "Trang 2" được coi là cùng một dòng chân trang.
    return re.sub(r"\d+", "#", paragraph.strip().lower())


def normalize_pages(pages: list[Page]) -> list[Page]:
    """NFC + bỏ tiêu đề đầu trang / chân trang lặp lại ở nhiều trang.

    Quy tắc đơn giản: đoạn ngắn (< 80 ký tự) xuất hiện ở >= 60% số trang thì coi là
    header/footer. Chỉ áp dụng khi có từ 3 trang trở lên, vì ít trang thì không đủ căn cứ.
    """
    cleaned = [Page(p.number, normalize_text(p.text), p.label) for p in pages]
    if len(cleaned) < 3:
        return cleaned

    counts = Counter()
    for p in cleaned:
        keys = {_key(para) for para in p.text.split("\n\n") if 0 < len(para) < 80}
        counts.update(keys)
    repeated = {k for k, n in counts.items() if n >= 0.6 * len(cleaned)}

    result = []
    for p in cleaned:
        kept = [para for para in p.text.split("\n\n") if _key(para) not in repeated]
        result.append(Page(p.number, "\n\n".join(kept), p.label))
    return result
