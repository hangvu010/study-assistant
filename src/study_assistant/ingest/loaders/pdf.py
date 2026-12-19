"""Đọc chữ trong file PDF theo từng trang, giữ số trang.

VÌ SAO giữ số trang ngay từ đầu: câu trả lời cuối cùng phải ghi "trang 3".
Nếu bước này làm mất số trang thì về sau không có cách nào đoán lại cho đúng.

Dùng PyMuPDF. Lưu ý license AGPL: nếu sau này cần đổi sang
pypdfium2 thì chỉ phải viết lại đúng file này, vì phần còn lại chỉ cần list[Page].
"""
from pathlib import Path

import pymupdf  # thư viện PyMuPDF (tên cũ: fitz)

from study_assistant.core.types import Page
from study_assistant.ingest.chunker import HEADING_RE, is_heading
from study_assistant.ingest.normalize import normalize_pages


def clean_pdf_line(line: str) -> str:
    """Làm sạch tiêu đề PDF bị lặp do font in đậm giả (ví dụ 'Part Part 1: 1: ...')."""
    words = line.split()
    if len(words) >= 4 and len(words) % 2 == 0:
        half = len(words) // 2
        if words[:half] == words[half:]:
            words = words[:half]
    if len(words) <= 24:
        deduped: list[str] = []
        i = 0
        # Gộp các cụm 1..4 từ lặp liên tiếp ở phần đầu tiêu đề (vd 'Switching Task Switching Task ...').
        while i < len(words):
            matched_span = 0
            if i <= 4:
                for span in range(min(4, (len(words) - i) // 2), 0, -1):
                    if words[i : i + span] == words[i + span : i + 2 * span]:
                        matched_span = span
                        break
            if matched_span:
                deduped.extend(words[i : i + matched_span])
                i += 2 * matched_span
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


def _is_heading_candidate(text: str) -> bool:
    return (
        len(text) <= 100
        and not text.endswith((".", "?", "!", ";", ","))
        and not text.startswith(("•", "-", "*"))
        and (len(text.split()) >= 2 or bool(HEADING_RE.match(text)))
    )


def _matches_broken_triple(a: str, b: str, c: str) -> bool:
    if len(b) <= len(a) or len(b) <= len(c) or not _is_heading_candidate(b):
        return False
    a_prefix = a.casefold().rstrip("-−– ")
    b_cf = b.casefold()
    c_cf = c.casefold()
    return (
        bool(a_prefix)
        and b_cf.startswith(a_prefix)
        and b_cf.endswith(c_cf)
        and len(a) + len(c) >= len(b) - 3
    )


def extract_block_paragraphs(raw_text: str) -> list[str]:
    """Tách block PyMuPDF thành các đoạn, tách riêng tiêu đề fake-bold khỏi đoạn thân."""
    cleaned_lines = [clean_pdf_line(raw) for raw in raw_text.splitlines()]
    cleaned_lines = [line for line in cleaned_lines if line]
    if not cleaned_lines:
        return []

    deduped: list[tuple[str, bool]] = []
    i = 0
    while i < len(cleaned_lines):
        if i + 2 < len(cleaned_lines) and _matches_broken_triple(
            cleaned_lines[i], cleaned_lines[i + 1], cleaned_lines[i + 2]
        ):
            deduped.append((cleaned_lines[i + 1], True))
            i += 3
            continue
        if (
            i + 1 < len(cleaned_lines)
            and cleaned_lines[i] == cleaned_lines[i + 1]
            and _is_heading_candidate(cleaned_lines[i])
        ):
            deduped.append((cleaned_lines[i], True))
            i += 2
            continue
        deduped.append((cleaned_lines[i], False))
        i += 1

    paragraphs: list[str] = []
    body_lines: list[str] = []
    for line, is_dup_heading in deduped:
        if is_dup_heading or is_heading(line):
            if body_lines:
                paragraphs.append(" ".join(body_lines))
                body_lines = []
            paragraphs.append(line)
        else:
            body_lines.append(line)
    if body_lines:
        paragraphs.append(" ".join(body_lines))
    return paragraphs


def load_pdf(path: Path | str) -> tuple[list[Page], list[str]]:
    """Trả về (danh sách trang, danh sách cảnh báo)."""
    pages: list[Page] = []
    warnings: list[str] = []
    image_slides: list[int] = []
    with pymupdf.open(str(path)) as doc:
        for index, page in enumerate(doc):
            # "blocks" = các khối chữ PyMuPDF tìm được; mỗi khối thường là 1 đoạn hoặc 1 tiêu đề.
            # sort=True: sắp theo thứ tự đọc từ trên xuống, trái sang phải.
            paragraphs = []
            for block in page.get_text("blocks", sort=True):
                text, block_type = block[4], block[6]
                if block_type != 0:  # 1 = ảnh, bỏ qua
                    continue
                paragraphs.extend(extract_block_paragraphs(text))
            text = "\n\n".join(paragraphs)  # dòng trống = ranh giới đoạn, chunker sẽ dựa vào đây
            stripped_len = len(text.strip())
            if stripped_len == 0:
                warnings.append(f"Trang {index + 1} không có chữ (có thể là ảnh scan).")
            elif stripped_len < 120 and page.get_images():
                image_slides.append(index + 1)
            pages.append(Page(number=index + 1, text=text))

    if image_slides:
        listed = ", ".join(map(str, image_slides[:10]))
        if len(image_slides) > 10:
            listed += "…"
        warnings.append(
            f"Phát hiện {len(image_slides)} trang có ảnh/sơ đồ ít chữ (chưa hỗ trợ OCR): trang {listed}."
        )

    if pages and all(not p.text.strip() for p in pages):
        raise ValueError("PDF không có lớp chữ, cần OCR (chưa hỗ trợ trong MVP).")
    return normalize_pages(pages), warnings
