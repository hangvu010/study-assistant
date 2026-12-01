"""Biến đoạn văn thành vector 384 số bằng multilingual-e5-small (chạy CPU).

VÌ SAO cần vector: BM25 chỉ khớp đúng từ. Hỏi "cách sắp thứ tự dãy số" thì BM25 không
thấy đoạn viết "thuật toán sắp xếp". Vector biểu diễn NGHĨA, nên hai câu cùng nghĩa
khác chữ vẫn có vector gần nhau.

VÌ SAO có tiền tố "query: " và "passage: ": model e5 được huấn luyện như vậy;
tác giả model yêu cầu thêm, bỏ đi thì kết quả tìm kiếm kém hơn.
VÌ SAO chạy CPU: để dành GPU 4 GB cho LLM. e5-small nhỏ (118 triệu tham số) nên CPU đủ nhanh.
"""
from pathlib import Path

import numpy as np

from study_assistant import config


class E5Embedder:
    dim = 384

    def __init__(self, model_dir: Path = config.EMBEDDING_DIR):
        # import ở đây (không đặt đầu file) vì torch nạp mất vài giây; chỉ nạp khi thật sự cần.
        from sentence_transformers import SentenceTransformer
        self.model = SentenceTransformer(str(model_dir), device="cpu")
        self.model.max_seq_length = 512

    def _encode(self, texts: list[str]) -> np.ndarray:
        # normalize_embeddings=True: đưa độ dài vector về 1, để tích vô hướng = cosine.
        return self.model.encode(texts, batch_size=16, normalize_embeddings=True,
                                 convert_to_numpy=True).astype(np.float32)

    def encode_passages(self, texts: list[str]) -> np.ndarray:
        return self._encode(["passage: " + t for t in texts])

    def encode_query(self, text: str) -> np.ndarray:
        return self._encode(["query: " + text])[0]
