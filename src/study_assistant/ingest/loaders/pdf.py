"""Đọc chữ trong file PDF theo từng trang, giữ số trang.

VÌ SAO giữ số trang ngay từ đầu: câu trả lời cuối cùng phải ghi "trang 3".
Nếu bước này làm mất số trang thì về sau không có cách nào đoán lại cho đúng.

Dùng PyMuPDF. Lưu ý license AGPL: nếu sau này cần đổi sang
pypdfium2 thì chỉ phải viết lại đúng file này, vì phần còn lại chỉ cần list[Page].
"""
from pathlib import Path

import pymupdf  # thư viện PyMuPDF (tên cũ: fitz)

from study_assistant.core.types import Page
from study_assistant.ingest.normalize import normalize_pages


def clean_pdf_line(line: str) -> str:
    """Làm sạch tiêu đề PDF bị lặp do font in đậm giả (ví dụ 'Part Part 1: 1: ...')."""
    words = line.split()
    if len(words) >= 4 and len(words) % 2 == 0:
        half = len(words) // 2
        if words[:half] == words[half:]:
            words = words[:half]
    if len(words) <= 12:
        deduped: list[str] = []
        i = 0
        # Gộp cặp từ giống hệt nhau ở đầu dòng ngắn (kiểu 'Part Part 1: 1:').
        while i < len(words):
            if i + 1 < len(words) and words[i] == words[i + 1] and i <= 4:
                deduped.append(words[i])
                i += 2
            else:
                deduped.extend(words[i:])
                break
        words = deduped
        # Nếu phần đuôi lặp lại nguyên cụm (ví dụ '... MS Project UI MS Project UI'), rút một nửa.
        for start in range(len(words)):
            tail = words[start:]
            if len(tail) >= 4 and len(tail) % 2 == 0:
                half = len(tail) // 2
                if tail[:half] == tail[half:]:
                    words = words[:start] + tail[:half]
                    break
    return " ".join(words)


def load_pdf(path: Path | str) -> tuple[list[Page], list[str]]:
    """Trả về (danh sách trang, danh sách cảnh báo)."""
    pages: list[Page] = []
    warnings: list[str] = []
    with pymupdf.open(str(path)) as doc:
        for index, page in enumerate(doc):
            # "blocks" = các khối chữ PyMuPDF tìm được; mỗi khối thường là 1 đoạn hoặc 1 tiêu đề.
            # sort=True: sắp theo thứ tự đọc từ trên xuống, trái sang phải.
            paragraphs = []
            for block in page.get_text("blocks", sort=True):
                text, block_type = block[4], block[6]
                if block_type != 0:  # 1 = ảnh, bỏ qua
                    continue
                # Trong PDF, mỗi dòng bị ngắt bằng "\n" dù vẫn cùng một câu -> nối lại bằng dấu cách.
                lines: list[str] = []
                for raw_line in text.splitlines():
                    cleaned = clean_pdf_line(raw_line)
                    if cleaned and (not lines or cleaned != lines[-1]):
                        lines.append(cleaned)
                paragraph = " ".join(lines)
                if paragraph:
                    paragraphs.append(paragraph)
            text = "\n\n".join(paragraphs)  # dòng trống = ranh giới đoạn, chunker sẽ dựa vào đây
            if not text.strip():
                warnings.append(f"Trang {index + 1} không có chữ (có thể là ảnh scan).")
            pages.append(Page(number=index + 1, text=text))

    if pages and all(not p.text.strip() for p in pages):
        raise ValueError("PDF không có lớp chữ, cần OCR (chưa hỗ trợ trong MVP).")
    return normalize_pages(pages), warnings
