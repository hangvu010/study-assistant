"""Đếm token theo đúng bộ tách token của model embedding (e5-small).

VÌ SAO phải đếm token chứ không đếm chữ: model chỉ "đọc" được 512 token, phần thừa bị
cắt mất mà không báo lỗi. Một từ tiếng Việt có thể là 1-3 token, nên đếm chữ không chính xác.

Chỉ nạp file tokenizer.json (vài MB, không cần torch) nên rất nhẹ.
"""
from functools import lru_cache
from pathlib import Path

from tokenizers import Tokenizer

from study_assistant import config


@lru_cache(maxsize=1)
def _load(path: str) -> Tokenizer:
    return Tokenizer.from_file(path)


def make_e5_counter(model_dir: Path = config.EMBEDDING_DIR):
    """Trả về một hàm count(text) -> số token (không tính token đặc biệt <s> </s>)."""
    tok = _load(str(Path(model_dir) / "tokenizer.json"))

    def count(text: str) -> int:
        return len(tok.encode(text, add_special_tokens=False).ids)

    return count


def word_counter(text: str) -> int:
    """Bộ đếm "giả" = đếm số chữ. Dùng trong unit test để không cần file model."""
    return len(text.split())
