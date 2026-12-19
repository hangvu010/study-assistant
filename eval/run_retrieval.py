"""Chạy đánh giá 4 cấu hình truy hồi trên bộ benchmark 200 câu + quét ngưỡng từ chối Lớp 1.

    python eval/run_retrieval.py
    python eval/run_retrieval.py --benchmark eval/private/benchmark_200.jsonl --docs-dir eval/private

File kết quả xuất vào eval/results/exp_000/retrieval.json (KHÔNG chứa trích đoạn tài liệu gốc).
"""
from __future__ import annotations

import argparse
import json
import platform
import shutil
import subprocess
import sys
import tempfile
import time
from collections import defaultdict
from pathlib import Path

import psutil

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from eval.metrics import bootstrap_ci, hit_at_k, mrr_at_k, ndcg_at_k, recall_at_k, threshold_sweep
from study_assistant import config
from study_assistant.core.model_manager import ModelManager
from study_assistant.index import faiss_store, fts
from study_assistant.ingest.normalize import normalize_text
from study_assistant.ingest.service import ingest_file
from study_assistant.retrieval.fusion import rrf
from study_assistant.retrieval.pipeline import RAGPipeline
from study_assistant.storage import db

DENSE_GRID = [0.70, 0.72, 0.74, 0.75, 0.76, 0.77, 0.78, 0.79, 0.80, 0.82, 0.85]


def _norm(text: str) -> str:
    return " ".join(normalize_text(str(text)).split()).casefold()


def _git_commit() -> str:
    try:
        done = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=str(ROOT), capture_output=True, text=True, check=False,
        )
        return done.stdout.strip() or "unknown"
    except OSError:
        return "unknown"


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, round((pct / 100.0) * (len(ordered) - 1)))
    return round(ordered[idx], 2)


def _summarize_metrics(rows: list[dict]) -> dict:
    if not rows:
        return {"count": 0}
    rec = [r["recall_5"] for r in rows]
    hit = [r["hit_5"] for r in rows]
    mrr = [r["mrr_10"] for r in rows]
    ndcg = [r["ndcg_5"] for r in rows]
    lat = [r["latency_ms"] for r in rows]

    def fmt_ci(vals: list[float]) -> dict:
        m, lo, hi = bootstrap_ci(vals, n_resamples=1000, seed=42)
        return {"mean": round(m, 4), "ci95": [round(lo, 4), round(hi, 4)]}

    return {
        "count": len(rows),
        "recall_at_5": fmt_ci(rec),
        "hit_at_5": fmt_ci(hit),
        "mrr_at_10": fmt_ci(mrr),
        "ndcg_at_5": fmt_ci(ndcg),
        "latency_median_ms": _percentile(lat, 50),
        "latency_p95_ms": _percentile(lat, 95),
    }


def _map_gold_chunk_ids(conn, notebook_id: int, records: list[dict]) -> dict[str, set[int]]:
    doc_rows = conn.execute(
        "SELECT id, path FROM documents WHERE notebook_id = ?", (notebook_id,),
    ).fetchall()
    by_name: dict[str, list[dict]] = defaultdict(list)
    for d in doc_rows:
        name = Path(d["path"]).name
        chunks = conn.execute(
            "SELECT id, page_start, page_end, text FROM chunks WHERE document_id = ? ORDER BY ord",
            (d["id"],),
        ).fetchall()
        for ch in chunks:
            by_name[name].append({
                "id": int(ch["id"]),
                "page_start": int(ch["page_start"]),
                "page_end": int(ch["page_end"]),
                "norm": _norm(ch["text"]),
            })

    mapping: dict[str, set[int]] = {}
    for rec in records:
        if not rec["answerable"]:
            mapping[rec["id"]] = set()
            continue
        ids: set[int] = set()
        for g in rec["gold"]:
            qnorm = _norm(g["quote"])
            page = int(g["page"])
            for ch in by_name.get(g["doc"], []):
                if ch["page_start"] <= page <= ch["page_end"] and qnorm in ch["norm"]:
                    ids.add(ch["id"])
        mapping[rec["id"]] = ids
    return mapping


def _eval_config(name: str, per_q: list[dict]) -> dict:
    by_cat: dict[str, list[dict]] = defaultdict(list)
    by_lang: dict[str, list[dict]] = defaultdict(list)
    for row in per_q:
        by_cat[row["category"]].append(row)
        by_lang[row["lang_pair"]].append(row)
    return {
        "name": name,
        "overall": _summarize_metrics(per_q),
        "by_category": {k: _summarize_metrics(v) for k, v in sorted(by_cat.items())},
        "by_lang_pair": {k: _summarize_metrics(v) for k, v in sorted(by_lang.items())},
    }


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Đánh giá 4 cấu hình truy hồi và quét ngưỡng.")
    parser.add_argument("--benchmark", type=Path, default=Path("eval/private/benchmark_200.jsonl"))
    parser.add_argument("--docs-dir", type=Path, default=Path("eval/private"))
    parser.add_argument("--out", type=Path, default=Path("eval/results/exp_000/retrieval.json"))
    args = parser.parse_args(argv)

    records = [
        json.loads(line)
        for line in args.benchmark.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    tmp = Path(tempfile.mkdtemp(prefix="sa_eval_ret_"))
    try:
        conn = db.connect(tmp / "eval.db")
        faiss_dir = tmp / "faiss"
        models = ModelManager()
        nb = db.create_notebook(conn, "Benchmark_200")

        t_ing = time.perf_counter()
        doc_stats = []
        total_chunks = 0
        for path in sorted(args.docs_dir.iterdir()):
            if not path.is_file() or path.suffix.lower() not in {".pdf", ".docx", ".pptx"}:
                continue
            info = ingest_file(conn, models, nb, path, faiss_dir=faiss_dir)
            doc_stats.append({
                "kind": info["kind"],
                "pages": info["pages"],
                "chunks": info["chunks"],
            })
            total_chunks += info["chunks"]
        ingest_s = round(time.perf_counter() - t_ing, 2)

        gold_map = _map_gold_chunk_ids(conn, nb, records)
        rag = RAGPipeline(conn, models, faiss_dir=faiss_dir)
        embedder = models.get_embedder()

        mode_rows: dict[str, list[dict]] = {
            "bm25_raw": [],
            "dense": [],
            "hybrid_raw_rrf": [],
            "hybrid_app": [],
        }
        gate_records: list[dict] = []

        for rec in records:
            qid = rec["id"]
            question = rec["question"]
            gold_ids = gold_map[qid]

            # 1. BM25 gốc
            t0 = time.perf_counter()
            bm25_raw = fts.search(conn, nb, question, k=config.TOP_K_EACH)
            t_bm25 = (time.perf_counter() - t0) * 1000

            # 2. Dense (e5-small + FAISS)
            t0 = time.perf_counter()
            qvec = embedder.encode_query(question)
            dense_hits = faiss_store.search(faiss_dir, nb, qvec, k=config.TOP_K_EACH)
            t_dense = (time.perf_counter() - t0) * 1000

            # 3. Hybrid RRF 1:1 cũ
            t0 = time.perf_counter()
            hybrid_raw = rrf([bm25_raw, dense_hits], top_n=config.TOP_K_EACH)
            t_hraw = t_bm25 + t_dense + (time.perf_counter() - t0) * 1000

            # 4. Hybrid app hiện tại (contextual_search + weighted RRF + Dense-1 anchor)
            t0 = time.perf_counter()
            bm25_ctx, bm25_w = fts.contextual_search(conn, nb, question, k=config.TOP_K_EACH)
            hybrid_app = rrf([bm25_ctx, dense_hits], top_n=config.TOP_K_EACH, weights=[bm25_w, 1.0])
            t_happ = t_dense + (time.perf_counter() - t0) * 1000

            best_dense = float(dense_hits[0].score) if dense_hits else 0.0
            best_bm25_ctx = float(bm25_ctx[0].score) if bm25_ctx else 0.0
            best_bm25_raw = float(bm25_raw[0].score) if bm25_raw else 0.0
            gate_records.append({
                "id": qid,
                "category": rec["category"],
                "lang_pair": rec["lang_pair"],
                "answerable": rec["answerable"],
                "best_dense": round(best_dense, 4),
                "best_bm25": round(best_bm25_ctx, 4),
                "best_bm25_raw": round(best_bm25_raw, 4),
                "bm25_weight": bm25_w,
            })

            if not rec["answerable"]:
                continue

            for mname, hits, lat in (
                ("bm25_raw", bm25_raw, t_bm25),
                ("dense", dense_hits, t_dense),
                ("hybrid_raw_rrf", hybrid_raw, t_hraw),
                ("hybrid_app", hybrid_app, t_happ),
            ):
                ids = [h.chunk_id for h in hits]
                mode_rows[mname].append({
                    "id": qid,
                    "category": rec["category"],
                    "lang_pair": rec["lang_pair"],
                    "recall_5": recall_at_k(ids, gold_ids, k=5),
                    "hit_5": hit_at_k(ids, gold_ids, k=5),
                    "mrr_10": mrr_at_k(ids, gold_ids, k=10),
                    "ndcg_5": ndcg_at_k(ids, gold_ids, k=5),
                    "latency_ms": round(lat, 2),
                })

        _ = rag
        sweep = threshold_sweep(
            gate_records,
            DENSE_GRID,
            bm25_min=config.MIN_BM25_SCORE,
            dense_with_bm25=config.MIN_DENSE_WITH_BM25,
        )
        peak_rss_mb = round(psutil.Process().memory_info().peak_wset / 1e6)

        report = {
            "meta": {
                "git_commit": _git_commit(),
                "machine": f"{platform.node()} | {platform.platform()} | {platform.processor() or 'CPU'}",
                "embedding_model": str(config.EMBEDDING_DIR.name),
                "chunk_tokens": config.CHUNK_TOKENS,
                "chunk_overlap": config.CHUNK_OVERLAP,
                "top_k_each": config.TOP_K_EACH,
                "top_k_final": config.TOP_K_FINAL,
                "min_dense_score": config.MIN_DENSE_SCORE,
                "min_dense_with_bm25": config.MIN_DENSE_WITH_BM25,
                "min_bm25_score": config.MIN_BM25_SCORE,
                "total_questions": len(records),
                "answerable_questions": sum(1 for r in records if r["answerable"]),
                "unanswerable_questions": sum(1 for r in records if not r["answerable"]),
                "documents_count": len(doc_stats),
                "total_chunks": total_chunks,
                "ingest_seconds": ingest_s,
                "peak_rss_mb": peak_rss_mb,
            },
            "configs": {name: _eval_config(name, rows) for name, rows in mode_rows.items()},
            "threshold_sweep": sweep,
            "score_summary": {
                "answerable_dense_min": round(min(r["best_dense"] for r in gate_records if r["answerable"]), 4),
                "answerable_dense_median": _percentile([r["best_dense"] for r in gate_records if r["answerable"]], 50),
                "unanswerable_in_domain_dense_max": round(
                    max(r["best_dense"] for r in gate_records if r["lang_pair"] == "unanswerable_in_domain"), 4
                ),
                "unanswerable_in_domain_dense_median": _percentile(
                    [r["best_dense"] for r in gate_records if r["lang_pair"] == "unanswerable_in_domain"], 50
                ),
                "unanswerable_out_domain_dense_max": round(
                    max(r["best_dense"] for r in gate_records if r["lang_pair"] == "unanswerable_out_domain"), 4
                ),
                "unanswerable_out_domain_dense_median": _percentile(
                    [r["best_dense"] for r in gate_records if r["lang_pair"] == "unanswerable_out_domain"], 50
                ),
            },
        }
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Đã ghi {args.out}")
        print(json.dumps({
            "meta": report["meta"],
            "score_summary": report["score_summary"],
            "overall": {k: v["overall"] for k, v in report["configs"].items()},
        }, ensure_ascii=False, indent=2))
        models.release_all()
        conn.close()
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
