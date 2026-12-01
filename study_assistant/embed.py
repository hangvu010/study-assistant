"""Embedding. Lớp hash chỉ dùng trong test. Bản chạy thật dùng multilingual-e5-small trên CPU."""

from __future__ import annotations

import numpy as np

E5_MODEL = "intfloat/multilingual-e5-small"


def _normalize(matrix: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return matrix / norms


class HashEmbedder:
    """Vector giả, ổn định trong một process. Không dùng để chấm điểm thật."""

    dim = 64

    def embed_query(self, text: str) -> np.ndarray:
        return self.embed_passages([text])[0]

    def embed_passages(self, texts: list[str]) -> np.ndarray:
        matrix = np.zeros((len(texts), self.dim), dtype=np.float32)
        for row, text in enumerate(texts):
            for token in text.lower().split():
                matrix[row, hash(token) % self.dim] += 1.0
        return _normalize(matrix)

    def close(self) -> None:
        return None


class E5Embedder:
    """e5 bắt buộc tiền tố query:/passage:. Thiếu tiền tố thì điểm cosine không còn ý nghĩa."""

    def __init__(self) -> None:
        from sentence_transformers import SentenceTransformer

        self._model = SentenceTransformer(E5_MODEL, device="cpu")

    def embed_query(self, text: str) -> np.ndarray:
        return self.embed_passages([text], prefix="query: ")[0]

    def embed_passages(self, texts: list[str], prefix: str = "passage: ") -> np.ndarray:
        if not texts:
            width = self._model.get_sentence_embedding_dimension()
            return np.zeros((0, width), dtype=np.float32)
        vectors = self._model.encode(
            [prefix + text for text in texts],
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        return np.asarray(vectors, dtype=np.float32)

    def close(self) -> None:
        # sentence-transformers giữ tensor. Gán None rồi để ModelManager gc.
        self._model = None
