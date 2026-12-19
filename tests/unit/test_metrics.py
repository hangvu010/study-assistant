"""Unit test cho eval/metrics.py (kiểm chứng tính tay, bootstrap tất định và quét ngưỡng)."""
import math

import pytest

from eval.metrics import bootstrap_ci, hit_at_k, mrr_at_k, ndcg_at_k, recall_at_k, threshold_sweep


def test_retrieval_metrics_match_hand_calculation():
    retrieved = [10, 20, 30, 40, 50, 60]
    gold = {20, 40}
    assert recall_at_k(retrieved, gold, k=5) == pytest.approx(1.0)
    assert recall_at_k(retrieved, gold, k=2) == pytest.approx(0.5)
    assert hit_at_k(retrieved, gold, k=1) == pytest.approx(0.0)
    assert hit_at_k(retrieved, gold, k=2) == pytest.approx(1.0)
    assert mrr_at_k(retrieved, gold, k=10) == pytest.approx(0.5)
    # DCG@5 = 1/log2(3) + 1/log2(5), IDCG@5 = 1/log2(2) + 1/log2(3)
    dcg = 1.0 / math.log2(3) + 1.0 / math.log2(5)
    idcg = 1.0 / math.log2(2) + 1.0 / math.log2(3)
    assert ndcg_at_k(retrieved, gold, k=5) == pytest.approx(dcg / idcg)
    # Trùng id trong kết quả không được tính đôi DCG.
    assert ndcg_at_k([20, 20, 10], {20, 40}, k=3) == pytest.approx(1.0 / idcg)


def test_metrics_handle_empty_gold():
    assert recall_at_k([1, 2], [], k=5) == 0.0
    assert hit_at_k([1, 2], [], k=5) == 0.0
    assert mrr_at_k([1, 2], [], k=10) == 0.0
    assert ndcg_at_k([1, 2], [], k=5) == 0.0


def test_bootstrap_ci_deterministic_and_bounded():
    values = [1.0, 1.0, 0.5, 0.0, 1.0, 0.5, 1.0, 0.0]
    ci1 = bootstrap_ci(values, n_resamples=500, seed=42)
    ci2 = bootstrap_ci(values, n_resamples=500, seed=42)
    assert ci1 == ci2
    mean, low, high = ci1
    assert mean == pytest.approx(sum(values) / len(values))
    assert low <= mean <= high


def test_threshold_sweep_synthetic():
    records = [
        {"answerable": True, "best_dense": 0.85, "best_bm25": 2.0, "lang_pair": "vi-vi"},
        {"answerable": True, "best_dense": 0.72, "best_bm25": 2.5, "lang_pair": "vi-vi"},
        {"answerable": False, "best_dense": 0.70, "best_bm25": 0.0, "lang_pair": "unanswerable_out_domain"},
        {"answerable": False, "best_dense": 0.79, "best_bm25": 0.0, "lang_pair": "unanswerable_in_domain"},
    ]
    rows = threshold_sweep(records, [0.75, 0.80], bm25_min=1.5, dense_with_bm25=0.68)
    assert len(rows) == 2

    at_75 = rows[0]
    # Dense-only @0.75: answerable 0.72 bị từ chối sai (1/2); unanswerable 0.70 bị từ chối đúng (1/2).
    assert at_75["dense_only"]["true_refusal_rate"] == pytest.approx(0.5)
    assert at_75["dense_only"]["false_refusal_rate"] == pytest.approx(0.5)
    assert at_75["dense_only"]["out_domain_refused_rate"] == pytest.approx(1.0)
    assert at_75["dense_only"]["in_domain_refused_rate"] == pytest.approx(0.0)
    # Hybrid-gate @0.75: answerable 0.72 được BM25=2.5 (>=1.5) & dense>=0.68 cứu -> frr = 0.0!
    assert at_75["hybrid_gate"]["false_refusal_rate"] == pytest.approx(0.0)
    assert at_75["hybrid_gate"]["true_refusal_rate"] == pytest.approx(0.5)
    assert at_75["hybrid_gate"]["balanced_accuracy"] == pytest.approx(0.75)
