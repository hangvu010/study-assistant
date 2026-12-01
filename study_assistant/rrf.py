"""Reciprocal Rank Fusion.

Công thức lấy từ Cormack, Clarke và Buettcher (SIGIR 2009):
điểm = tổng 1 / (k + hạng). k = 60 như bài báo.
Không chép mã từ dự án AGPL. Chỉ có công thức.
"""

from __future__ import annotations

from study_assistant.constants import RRF_K


def fuse(rankings: list[list[int]], k: int = RRF_K) -> list[tuple[int, float]]:
    """Gộp các danh sách id đã xếp hạng. Id đứng trước trong mỗi danh sách là tốt hơn."""
    scores: dict[int, float] = {}
    for ranking in rankings:
        for rank, chunk_id in enumerate(ranking, start=1):
            scores[chunk_id] = scores.get(chunk_id, 0.0) + 1.0 / (k + rank)
    ordered = sorted(scores.items(), key=lambda item: item[1], reverse=True)
    return ordered
