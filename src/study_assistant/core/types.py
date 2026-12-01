"""Các kiểu dữ liệu dùng chung. Chỉ là "hộp đựng dữ liệu", không có logic.

VÌ SAO dùng dataclass: thay vì truyền dict {"text":..., "page":...} dễ gõ sai tên khoá,
dataclass cho biết rõ mỗi thứ có những trường nào.
"""
from dataclasses import dataclass, field


@dataclass
class Page:
    """Một trang PDF, một đoạn DOCX, hoặc một slide. number đếm từ 1."""
    number: int
    text: str
    # Nhãn trích dẫn riêng (DOCX: "Chương 1 · đoạn 4", PPTX: "slide 2"). PDF để trống.
    label: str = ""


@dataclass
class Chunk:
    """Một đoạn văn bản dùng để tìm kiếm. Luôn mang theo số trang để trích dẫn sau này."""
    text: str
    page_start: int
    page_end: int
    n_tokens: int
    # Rỗng với PDF (UI ghép "trang a–b"). DOCX/PPTX ghi nhãn của phần nội dung mới.
    label: str = ""


@dataclass
class Hit:
    """Một kết quả tìm kiếm: đoạn nào (chunk_id), điểm bao nhiêu, đứng hạng mấy."""
    chunk_id: int
    score: float
    rank: int


@dataclass
class Source:
    """Một nguồn đưa vào prompt, được đánh số [marker]. Số trang lấy từ CSDL, không từ LLM."""
    marker: int
    chunk_id: int
    document_title: str
    page_start: int
    page_end: int
    text: str = ""
    path: str = ""
    locator: str = ""

    def page_label(self) -> str:
        # DOCX/PPTX đã có nhãn riêng. PDF để locator rỗng và ghép từ số trang trong CSDL.
        if self.locator:
            return self.locator
        if self.page_start == self.page_end:
            return f"trang {self.page_start}"
        return f"trang {self.page_start}–{self.page_end}"


@dataclass
class Answer:
    text: str
    citations: list[Source] = field(default_factory=list)   # chỉ những trích dẫn hợp lệ
    invalid_markers: list[int] = field(default_factory=list)  # số [k] LLM bịa ra, đã bị loại
    refused: bool = False
    stats: dict = field(default_factory=dict)
