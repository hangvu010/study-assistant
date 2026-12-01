import pytest

from study_assistant.core.types import Hit
from study_assistant.retrieval.fusion import rrf


def test_rrf_matches_hand_calculation():
    bm25 = [Hit(1, 9.0, 1), Hit(2, 5.0, 2), Hit(3, 1.0, 3)]
    dense = [Hit(3, 0.9, 1), Hit(1, 0.8, 2), Hit(4, 0.7, 3)]
    fused = rrf([bm25, dense], k=60)
    # Tính tay: id1 = 1/61 + 1/62 ; id3 = 1/63 + 1/61 ; id2 = 1/62 ; id4 = 1/63
    assert [h.chunk_id for h in fused] == [1, 3, 2, 4]
    assert fused[0].score == pytest.approx(1 / 61 + 1 / 62)
    assert fused[1].score == pytest.approx(1 / 63 + 1 / 61)
    assert [h.rank for h in fused] == [1, 2, 3, 4]


def test_rrf_top_n_and_empty():
    hits = [Hit(i, 0, i) for i in range(1, 21)]
    assert len(rrf([hits, []], top_n=10)) == 10
    assert rrf([[], []]) == []
