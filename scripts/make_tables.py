"""Sinh bảng Markdown tự động cho báo cáo từ các file JSON trong eval/results/.

    python scripts/make_tables.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _pct(val: float | None) -> str:
    return "—" if val is None else f"{val * 100:.1f}%"


def _ci(entry: dict) -> str:
    if not entry or "mean" not in entry:
        return "—"
    lo, hi = entry["ci95"]
    return f"{entry['mean']:.3f} [{lo:.3f}, {hi:.3f}]"


def build_tables(ret_path: Path, gen_path: Path, bench_path: Path) -> str:
    lines: list[str] = ["# Bảng số liệu đánh giá (sinh tự động từ JSON)", ""]

    if ret_path.exists():
        ret = json.loads(ret_path.read_text(encoding="utf-8"))
        m = ret["meta"]
        lines += [
            f"- **Commit:** `{m['git_commit']}` · **Máy:** {m['machine']}",
            (
                f"- **Embedding:** `{m['embedding_model']}` · **Chunk:** {m['chunk_tokens']}/{m['chunk_overlap']} · "
                f"**Tài liệu:** {m['documents_count']} file ({m['total_chunks']} chunk, ingest {m['ingest_seconds']} s)"
            ),
            f"- **Peak RSS truy hồi:** {m['peak_rss_mb']} MB",
            "",
            "## 1. So sánh 4 cấu hình truy hồi (170 câu có đáp án)",
            "",
            "| Cấu hình | Recall@5 (95% CI) | Hit@5 (95% CI) | MRR@10 (95% CI) | nDCG@5 (95% CI) | Độ trễ p50 / p95 (ms) |",
            "|---|---|---|---|---|---|",
        ]
        for cname in ("bm25_raw", "dense", "hybrid_raw_rrf", "hybrid_app"):
            ov = ret["configs"][cname]["overall"]
            lines.append(
                f"| `{cname}` | {_ci(ov['recall_at_5'])} | {_ci(ov['hit_at_5'])} | "
                f"{_ci(ov['mrr_at_10'])} | {_ci(ov['ndcg_5' if 'ndcg_5' in ov else 'ndcg_at_5'])} | "
                f"{ov['latency_median_ms']} / {ov['latency_p95_ms']} |"
            )

        lines += [
            "",
            "## 2. Kết quả `hybrid_app` theo loại câu hỏi và cặp ngôn ngữ",
            "",
            "| Nhóm | Số câu | Recall@5 | Hit@5 | MRR@10 | nDCG@5 |",
            "|---|---|---|---|---|---|",
        ]
        app_cfg = ret["configs"]["hybrid_app"]
        for cat, stats in app_cfg["by_category"].items():
            lines.append(
                f"| `cat:{cat}` | {stats['count']} | {stats['recall_at_5']['mean']:.3f} | "
                f"{stats['hit_at_5']['mean']:.3f} | {stats['mrr_at_10']['mean']:.3f} | "
                f"{stats['ndcg_at_5']['mean']:.3f} |"
            )
        for lp, stats in app_cfg["by_lang_pair"].items():
            lines.append(
                f"| `lang:{lp}` | {stats['count']} | {stats['recall_at_5']['mean']:.3f} | "
                f"{stats['hit_at_5']['mean']:.3f} | {stats['mrr_at_10']['mean']:.3f} | "
                f"{stats['ndcg_at_5']['mean']:.3f} |"
            )

        ss = ret["score_summary"]
        lines += [
            "",
            "## 3. Phân bố điểm cosine & quét ngưỡng từ chối Lớp 1 (200 câu)",
            "",
            f"- Có đáp án (170 câu): min `{ss['answerable_dense_min']}`, p50 `{ss['answerable_dense_median']}`",
            f"- Không đáp án gần chủ đề (15 câu): p50 `{ss['unanswerable_in_domain_dense_median']}`, max `{ss['unanswerable_in_domain_dense_max']}`",
            f"- Không đáp án ngoài chủ đề (15 câu): p50 `{ss['unanswerable_out_domain_dense_median']}`, max `{ss['unanswerable_out_domain_dense_max']}`",
            "",
            "| Ngưỡng `MIN_DENSE_SCORE` | Chế độ | Từ chối đúng (30) | Trong đó In-domain (15) | Out-domain (15) | Từ chối oan (170) | Balanced Acc | F1 Refusal |",
            "|---|---|---|---|---|---|---|---|",
        ]
        for row in ret["threshold_sweep"]:
            t = row["threshold"]
            for mode in ("dense_only", "hybrid_gate"):
                s = row[mode]
                lines.append(
                    f"| `{t:.2f}` | `{mode}` | {_pct(s['true_refusal_rate'])} | "
                    f"{_pct(s['in_domain_refused_rate'])} | {_pct(s['out_domain_refused_rate'])} | "
                    f"{_pct(s['false_refusal_rate'])} | {_pct(s['balanced_accuracy'])} | "
                    f"{s['f1_refusal']:.3f} |"
                )

    if gen_path.exists():
        gen = json.loads(gen_path.read_text(encoding="utf-8"))
        gm, gs = gen["meta"], gen["summary"]
        scope_label = (
            f"toàn bộ {gm['sample_size']} câu"
            if gm["sample_size"] >= 200
            else f"mẫu phân tầng {gm['sample_size']} câu"
        )
        lines += [
            "",
            f"## 4. Kiểm chứng sinh câu trả lời `{gm['model_name']}` ({scope_label})",
            "",
            "| Chỉ số | Kết quả |",
            "|---|---|",
            f"| Model | `{gm['model_name']}` |",
            f"| Trích đúng trang (`answerable`) | {gs['answerable_page_hit']} |",
            f"| Trích đúng chunk gold (`answerable`) | {gs['answerable_chunk_hit']} |",
            f"| Từ chối oan (`wrongly_refused`) | {gs['wrongly_refused']} |",
            f"| Từ chối đúng (`unanswerable`) | {gs['unanswerable_refused']} (gate1={gs['unanswerable_refused_gate1']}, llm2={gs['unanswerable_refused_llm2']}) |",
        ]
        if "unanswerable_in_domain_refused" in gs:
            lines.append(
                f"| Trong đó In-domain (`unanswerable_in_domain`) | {gs['unanswerable_in_domain_refused']} |"
            )
        if "unanswerable_out_domain_refused" in gs:
            lines.append(
                f"| Trong đó Out-domain (`unanswerable_out_domain`) | {gs['unanswerable_out_domain_refused']} |"
            )
        lines += [
            f"| Marker trích dẫn bịa (`invalid_markers`) | {gs['invalid_markers_total']} |",
            f"| Nguồn dự phòng (`fallback_citations`) | {gs['fallback_citations_total']} |",
            f"| Trung vị TTFT / tổng thời gian (ms) | {gs['median_first_token_ms']} / {gs['median_total_ms']} |",
            f"| Peak RSS | {gm['peak_rss_mb']} MB |",
        ]
        if gs.get("by_category") or gs.get("by_lang_pair"):
            lines += [
                "",
                "### Phân rã theo nhóm câu hỏi và cặp ngôn ngữ",
                "",
                "| Nhóm | Số câu | Page Hit | Chunk Hit | Từ chối | Marker bịa |",
                "|---|---|---|---|---|---|",
            ]
            for cat, stats in gs.get("by_category", {}).items():
                page_txt = "—" if cat == "unanswerable" else f"{stats['page_hit']}/{stats['count']}"
                chunk_txt = "—" if cat == "unanswerable" else f"{stats['chunk_hit']}/{stats['count']}"
                lines.append(
                    f"| `cat:{cat}` | {stats['count']} | {page_txt} | {chunk_txt} | "
                    f"{stats['refused']} | {stats['invalid_markers']} |"
                )
            for lp, stats in gs.get("by_lang_pair", {}).items():
                is_unans = lp.startswith("unanswerable")
                page_txt = "—" if is_unans else f"{stats['page_hit']}/{stats['count']}"
                chunk_txt = "—" if is_unans else f"{stats['chunk_hit']}/{stats['count']}"
                lines.append(
                    f"| `lang:{lp}` | {stats['count']} | {page_txt} | {chunk_txt} | "
                    f"{stats['refused']} | {stats['invalid_markers']} |"
                )

    if bench_path.exists():
        bench = json.loads(bench_path.read_text(encoding="utf-8"))
        bm = bench.get("metrics", {})
        lines += [
            "",
            "## 5. Đo hiệu năng LLM mặc định (`scripts/bench_llm.py`)",
            "",
            f"- Model: `{Path(bench.get('model_path', '')).name}` · GPU: `{bm.get('gpu_name')}` (driver `{bm.get('gpu_driver')}`)",
            f"- TTFT: `{bm.get('ttft_s')} s` · Decode: `{bm.get('decode_tok_s')} tok/s` · Tổng: `{bm.get('total_s')} s`",
            f"- RSS trước/đã nạp/sau đóng (MB): `{bm.get('rss_before_mb')}` / `{bm.get('rss_loaded_mb')}` / `{bm.get('rss_after_close_mb')}` · Peak RSS: `{bm.get('peak_rss_mb')} MB`",
            f"- VRAM trống trước/sau (MiB): `{bm.get('vram_free_mib_before')}` / `{bm.get('vram_free_mib_after')}`",
        ]

    return "\n".join(lines) + "\n"


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ret_path = ROOT / "eval/results/exp_000/retrieval.json"
    full_gen_path = ROOT / "eval/results/exp_000/generation_qwen4b_full200.json"
    sample_gen_path = ROOT / "eval/results/exp_000/generation_qwen4b_sample24.json"
    gen_path = full_gen_path if full_gen_path.exists() else sample_gen_path
    bench_path = ROOT / "eval/results/bench_VuNguyenHa.json"
    out_path = ROOT / "eval/results/exp_000/tables.md"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(build_tables(ret_path, gen_path, bench_path), encoding="utf-8")
    print(f"Đã ghi {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
