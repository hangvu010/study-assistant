"""Chạy kiểm chứng sinh câu trả lời trên benchmark 200 câu (mặc định mẫu phân tầng 24 câu).

    python eval/run_generation.py --limit 24
    python eval/run_generation.py --limit 0   # chạy toàn bộ 200 câu

Không lưu văn bản gốc của tài liệu hay câu trả lời đầy đủ chứa trích đoạn vào eval/results/.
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

from eval.run_retrieval import _map_gold_chunk_ids
from study_assistant import config
from study_assistant.core.model_manager import ModelManager
from study_assistant.ingest.service import ingest_file
from study_assistant.retrieval.pipeline import RAGPipeline
from study_assistant.storage import db

SAMPLE_QUOTA = {
    "definition": 4,
    "explanation": 4,
    "algorithm_formula": 4,
    "multi_chunk": 3,
    "multi_doc": 3,
    "unanswerable_in_domain": 3,
    "unanswerable_out_domain": 3,
}


def _git_commit() -> str:
    try:
        done = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=str(ROOT), capture_output=True, text=True, check=False,
        )
        return done.stdout.strip() or "unknown"
    except OSError:
        return "unknown"


def _select_stratified(records: list[dict], limit: int) -> list[dict]:
    if limit <= 0 or limit >= len(records):
        return records
    buckets: dict[str, list[dict]] = defaultdict(list)
    for rec in records:
        key = rec["lang_pair"] if rec["category"] == "unanswerable" else rec["category"]
        buckets[key].append(rec)

    selected: list[dict] = []
    for key, quota in SAMPLE_QUOTA.items():
        pool = buckets.get(key, [])
        if not pool:
            continue
        if len(pool) <= quota:
            selected.extend(pool)
        else:
            step = len(pool) / quota
            selected.extend(pool[int(i * step)] for i in range(quota))
    return selected[:limit]


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Chạy đánh giá sinh câu trả lời với LLM cục bộ.")
    parser.add_argument("--benchmark", type=Path, default=Path("eval/private/benchmark_200.jsonl"))
    parser.add_argument("--docs-dir", type=Path, default=Path("eval/private"))
    parser.add_argument("--limit", type=int, default=24)
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("eval/results/exp_000/generation_qwen4b_sample24.json"),
    )
    args = parser.parse_args(argv)

    records = [
        json.loads(line)
        for line in args.benchmark.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    chosen = _select_stratified(records, args.limit)

    tmp = Path(tempfile.mkdtemp(prefix="sa_eval_gen_"))
    try:
        conn = db.connect(tmp / "gen.db")
        faiss_dir = tmp / "faiss"
        models = ModelManager()
        nb = db.create_notebook(conn, "Benchmark_Gen")

        for path in sorted(args.docs_dir.iterdir()):
            if not path.is_file() or path.suffix.lower() not in {".pdf", ".docx", ".pptx"}:
                continue
            ingest_file(conn, models, nb, path, faiss_dir=faiss_dir)

        gold_map = _map_gold_chunk_ids(conn, nb, chosen)
        rag = RAGPipeline(conn, models, faiss_dir=faiss_dir)
        rows = []

        for idx, rec in enumerate(chosen, start=1):
            conn.execute("DELETE FROM messages WHERE notebook_id = ?", (nb,))
            conn.commit()
            t0 = time.perf_counter()
            ans = rag.ask(nb, rec["question"])
            wall_ms = round((time.perf_counter() - t0) * 1000)

            gold_ids = gold_map[rec["id"]]
            cited_ids = {s.chunk_id for s in ans.citations}
            gold_chunk_hit = bool(cited_ids & gold_ids) if rec["answerable"] else False
            gold_page_hit = False
            if rec["answerable"]:
                for g in rec["gold"]:
                    gdoc = g["doc"]
                    gpage = int(g["page"])
                    if any(
                        Path(s.path).name == gdoc and s.page_start <= gpage <= s.page_end
                        for s in ans.citations
                    ):
                        gold_page_hit = True
                        break

            refused_layer = None
            if ans.refused:
                refused_layer = "gate1" if "total_ms" not in ans.stats else "llm2"

            row = {
                "id": rec["id"],
                "category": rec["category"],
                "lang_pair": rec["lang_pair"],
                "answerable": rec["answerable"],
                "refused": ans.refused,
                "refused_layer": refused_layer,
                "gold_chunk_hit": gold_chunk_hit,
                "gold_page_hit": gold_page_hit,
                "invalid_markers_count": len(ans.invalid_markers),
                "fallback_citations": bool(ans.stats.get("fallback_citations", False)),
                "best_dense": ans.stats.get("best_dense"),
                "first_token_ms": ans.stats.get("first_token_ms"),
                "total_ms": ans.stats.get("total_ms"),
                "wall_ms": wall_ms,
                "answer_tokens": ans.stats.get("answer_tokens"),
            }
            rows.append(row)
            print(
                f"[{idx:2d}/{len(chosen)}] {rec['id']} ({rec['category']}): "
                f"refused={ans.refused}({refused_layer}) page_hit={gold_page_hit} "
                f"chunk_hit={gold_chunk_hit} invalid={len(ans.invalid_markers)} "
                f"wall={wall_ms}ms"
            )

        answerable = [r for r in rows if r["answerable"]]
        unanswerable = [r for r in rows if not r["answerable"]]
        gen_times = [r["total_ms"] for r in rows if r["total_ms"] is not None]
        first_times = [r["first_token_ms"] for r in rows if r["first_token_ms"] is not None]
        peak_rss_mb = round(psutil.Process().memory_info().peak_wset / 1e6)

        summary = {
            "meta": {
                "git_commit": _git_commit(),
                "machine": f"{platform.node()} | {platform.platform()} | {platform.processor() or 'CPU'}",
                "model_path": str(config.LLM_PATH),
                "model_name": config.LLM_PATH.name,
                "min_dense_score": config.MIN_DENSE_SCORE,
                "sample_size": len(rows),
                "answerable_count": len(answerable),
                "unanswerable_count": len(unanswerable),
                "peak_rss_mb": peak_rss_mb,
            },
            "summary": {
                "answerable_page_hit": f"{sum(r['gold_page_hit'] for r in answerable)}/{len(answerable)}",
                "answerable_chunk_hit": f"{sum(r['gold_chunk_hit'] for r in answerable)}/{len(answerable)}",
                "wrongly_refused": sum(r["refused"] for r in answerable),
                "unanswerable_refused": f"{sum(r['refused'] for r in unanswerable)}/{len(unanswerable)}",
                "unanswerable_refused_gate1": sum(r["refused_layer"] == "gate1" for r in unanswerable),
                "unanswerable_refused_llm2": sum(r["refused_layer"] == "llm2" for r in unanswerable),
                "invalid_markers_total": sum(r["invalid_markers_count"] for r in rows),
                "fallback_citations_total": sum(r["fallback_citations"] for r in answerable),
                "median_first_token_ms": sorted(first_times)[len(first_times) // 2] if first_times else None,
                "median_total_ms": sorted(gen_times)[len(gen_times) // 2] if gen_times else None,
            },
            "rows": rows,
        }
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\nĐã ghi {args.out}")
        print(json.dumps(summary["summary"], ensure_ascii=False, indent=2))
        models.release_all()
        conn.close()
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
