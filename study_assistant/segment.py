"""Tách từ tiếng Việt cho FTS5.

underthesea trả về cụm ('mật mã'). FTS5 với unicode61 cắt tại khoảng trắng,
nên cụm bị vỡ thành hai token và BM25 không còn thấy đúng từ ghép.
Dấu '_' được khai báo trong tokenchars để 'mật_mã' là một token.
"""

from __future__ import annotations


def segment(text: str) -> list[str]:
    from underthesea import word_tokenize

    parts = word_tokenize(text)
    if isinstance(parts, str):
        parts = parts.split()
    tokens: list[str] = []
    for part in parts:
        token = part.strip().replace(" ", "_")
        if token:
            tokens.append(token)
    return tokens


def to_fts_query(text: str) -> str:
    """Ghép token bằng OR.

    Câu hỏi của sinh viên hiếm khi chứa đủ mọi từ của một đoạn. AND mặc định
    của FTS5 dễ ra rỗng, rồi lớp từ chối thứ hai tưởng là không có tài liệu.
    """
    quoted: list[str] = []
    for token in segment(text):
        bare = token.strip("_").replace('"', "")
        if not bare or not any(ch.isalnum() for ch in bare):
            continue
        quoted.append(f'"{bare}"')
    return " OR ".join(quoted)
