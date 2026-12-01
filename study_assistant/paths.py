"""Đường dẫn Unicode. Máy mục tiêu là Windows với tên file tiếng Việt."""

from __future__ import annotations

import unicodedata
from pathlib import Path


def normalize_path(path: str | Path) -> Path:
    """Chuẩn NFC để 'ấ' gõ từ bàn phím trùng 'ấ' đọc từ hệ thống file.

    Windows lưu tên file bằng UTF-16. Cùng một chữ có thể là NFC hoặc NFD
    và nhìn giống hệt nhau. Nếu không chuẩn hóa, nạp lại một file sẽ bị tính
    thành hai tài liệu.
    """
    return Path(unicodedata.normalize("NFC", str(path)))
