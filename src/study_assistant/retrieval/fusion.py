"""Hợp nhất hai bảng xếp hạng (BM25 và vector) bằng RRF - Reciprocal Rank Fusion.

VÌ SAO RRF: điểm BM25 (vd 7,3) và điểm cosine (vd 0,84) khác thang đo, không cộng
thẳng được. RRF chỉ dùng THỨ HẠNG: đoạn đứng hạng r được cộng 1/(k + r).
Đoạn đứng cao ở cả hai bảng -> tổng lớn nhất -> lên đầu.
k = 60 là giá trị trong bài báo gốc (Cormack và cộng sự, 2009); k lớn làm hạng 1 và
hạng 5 chênh nhau ít hơn, tránh một bảng "át" hẳn bảng kia.
"""
from study_assistant import config
from study_assistant.core.types import Hit


def rrf(
    rankings: list[list[Hit]],
    k: int = config.RRF_K,
    top_n: int = 10,
    weights: list[float] | None = None,
) -> list[Hit]:
    if weights is None:
        weights = [1.0] * len(rankings)
    scores: dict[int, float] = {}
    for ranking, weight in zip(rankings, weights, strict=True):
        if weight <= 0.0:
            continue
        for hit in ranking:
            scores[hit.chunk_id] = scores.get(hit.chunk_id, 0.0) + weight / (k + hit.rank)
    # sorted ổn định: hai đoạn bằng điểm thì giữ thứ tự xuất hiện đầu tiên.
    ordered = sorted(scores.items(), key=lambda item: item[1], reverse=True)[:top_n]
    return [Hit(cid, score, rank) for rank, (cid, score) in enumerate(ordered, 1)]
