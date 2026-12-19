"""Các chỉ số đánh giá truy hồi, khoảng tin cậy bootstrap và quét ngưỡng từ chối."""
from __future__ import annotations

import math
import random
from collections.abc import Sequence


def recall_at_k(retrieved_ids: Sequence[int], gold_ids: Sequence[int] | set[int], k: int = 5) -> float:
    """Tỷ lệ chunk gold xuất hiện trong top-k kết quả trả về."""
    gold = set(gold_ids)
    if not gold:
        return 0.0
    top = set(retrieved_ids[:k])
    return len(top & gold) / len(gold)


def hit_at_k(retrieved_ids: Sequence[int], gold_ids: Sequence[int] | set[int], k: int = 5) -> float:
    """1.0 nếu có ít nhất một chunk gold nằm trong top-k, ngược lại 0.0."""
    gold = set(gold_ids)
    if not gold:
        return 0.0
    return 1.0 if (set(retrieved_ids[:k]) & gold) else 0.0


def mrr_at_k(retrieved_ids: Sequence[int], gold_ids: Sequence[int] | set[int], k: int = 10) -> float:
    """Reciprocal rank của chunk gold đầu tiên xuất hiện trong top-k."""
    gold = set(gold_ids)
    if not gold:
        return 0.0
    for rank, cid in enumerate(retrieved_ids[:k], start=1):
        if cid in gold:
            return 1.0 / rank
    return 0.0


def ndcg_at_k(retrieved_ids: Sequence[int], gold_ids: Sequence[int] | set[int], k: int = 5) -> float:
    """nDCG@k nhị phân: relevance = 1 nếu chunk thuộc gold_ids, ngược lại 0."""
    gold = set(gold_ids)
    if not gold:
        return 0.0
    dcg = 0.0
    seen: set[int] = set()
    for rank, cid in enumerate(retrieved_ids[:k], start=1):
        if cid in gold and cid not in seen:
            dcg += 1.0 / math.log2(rank + 1)
            seen.add(cid)
    ideal_hits = min(len(gold), k)
    idcg = sum(1.0 / math.log2(rank + 1) for rank in range(1, ideal_hits + 1))
    return dcg / idcg if idcg > 0 else 0.0


def bootstrap_ci(
    values: Sequence[float],
    n_resamples: int = 1000,
    seed: int = 42,
    alpha: float = 0.05,
) -> tuple[float, float, float]:
    """Trả về (mean, low, high) bằng lấy mẫu lại bootstrap 95% (tất định theo seed)."""
    if not values:
        return (0.0, 0.0, 0.0)
    n = len(values)
    mean = sum(values) / n
    if n == 1:
        return (mean, mean, mean)
    rng = random.Random(seed)
    samples = sorted(
        sum(values[rng.randrange(n)] for _ in range(n)) / n
        for _ in range(n_resamples)
    )
    low_idx = int((alpha / 2) * (n_resamples - 1))
    high_idx = int((1.0 - alpha / 2) * (n_resamples - 1))
    return (mean, samples[low_idx], samples[high_idx])


def _gate_stats(records: Sequence[dict], refused_flags: Sequence[bool]) -> dict:
    ans_total = 0
    ans_refused = 0
    un_total = 0
    un_refused = 0
    in_dom_total = 0
    in_dom_refused = 0
    out_dom_total = 0
    out_dom_refused = 0

    for rec, is_refused in zip(records, refused_flags, strict=True):
        if rec["answerable"]:
            ans_total += 1
            if is_refused:
                ans_refused += 1
        else:
            un_total += 1
            if is_refused:
                un_refused += 1
            lp = rec.get("lang_pair", "")
            if lp == "unanswerable_in_domain":
                in_dom_total += 1
                if is_refused:
                    in_dom_refused += 1
            elif lp == "unanswerable_out_domain":
                out_dom_total += 1
                if is_refused:
                    out_dom_refused += 1

    tpr = (un_refused / un_total) if un_total else 0.0
    frr = (ans_refused / ans_total) if ans_total else 0.0
    apr = 1.0 - frr
    bal_acc = 0.5 * (tpr + apr)
    tp = un_refused
    fp = ans_refused
    fn = un_total - un_refused
    denom = 2 * tp + fp + fn
    f1 = (2 * tp / denom) if denom else 0.0
    return {
        "true_refusal_rate": round(tpr, 4),
        "false_refusal_rate": round(frr, 4),
        "answerable_pass_rate": round(apr, 4),
        "balanced_accuracy": round(bal_acc, 4),
        "f1_refusal": round(f1, 4),
        "unanswerable_refused": un_refused,
        "unanswerable_total": un_total,
        "answerable_refused": ans_refused,
        "answerable_total": ans_total,
        "in_domain_refused_rate": round(in_dom_refused / in_dom_total, 4) if in_dom_total else None,
        "out_domain_refused_rate": round(out_dom_refused / out_dom_total, 4) if out_dom_total else None,
    }


def threshold_sweep(
    records: Sequence[dict],
    dense_grid: Sequence[float],
    bm25_min: float = 1.5,
    dense_with_bm25: float = 0.68,
) -> list[dict]:
    """Quét ngưỡng từ chối Lớp 1 cho cả chế độ dense-only lẫn hybrid-gate."""
    results: list[dict] = []
    for t in dense_grid:
        dense_refused = [r["best_dense"] < t for r in records]
        relaxed = max(dense_with_bm25, round(t - 0.07, 4))
        hybrid_refused = [
            not (r["best_dense"] >= t or (r.get("best_bm25", 0.0) >= bm25_min and r["best_dense"] >= relaxed))
            for r in records
        ]
        results.append({
            "threshold": round(float(t), 4),
            "bm25_min": bm25_min,
            "relaxed_dense": relaxed,
            "dense_only": _gate_stats(records, dense_refused),
            "hybrid_gate": _gate_stats(records, hybrid_refused),
        })
    return results
