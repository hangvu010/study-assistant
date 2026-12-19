"""Kiểm tra chuẩn M2 cho bộ benchmark 200 câu hỏi.

    python scripts/validate_benchmark.py
    python scripts/validate_benchmark.py --benchmark eval/private/benchmark_200.jsonl --docs-dir eval/private
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from study_assistant.ingest.chunker import chunk_pages
from study_assistant.ingest.loaders import load_document
from study_assistant.ingest.normalize import normalize_text
from study_assistant.nlp.token_counter import make_e5_counter

EXPECTED_COUNTS = {
    "definition": 40,
    "explanation": 40,
    "algorithm_formula": 40,
    "multi_chunk": 30,
    "multi_doc": 20,
    "unanswerable": 30,
}
ALLOWED_LANG_PAIRS = {
    "vi-vi",
    "vi-en",
    "mixed",
    "unanswerable_in_domain",
    "unanswerable_out_domain",
}


def _norm(text: str) -> str:
    return " ".join(normalize_text(str(text)).split()).casefold()


def load_doc_chunks(docs_dir: Path) -> dict[str, list[dict]]:
    """Đọc và chunk toàn bộ tài liệu bằng đúng hàm load_document + chunk_pages của app."""
    counter = make_e5_counter()
    catalog: dict[str, list[dict]] = {}
    for path in sorted(docs_dir.iterdir()):
        if not path.is_file() or path.suffix.lower() not in {".pdf", ".docx", ".pptx"}:
            continue
        pages, _warns = load_document(path)
        chunks = chunk_pages(pages, counter)
        catalog[path.name] = [
            {
                "ord": idx,
                "page_start": ch.page_start,
                "page_end": ch.page_end,
                "text": ch.text,
                "norm": _norm(ch.text),
            }
            for idx, ch in enumerate(chunks)
        ]
    return catalog


def validate(benchmark_path: Path, docs_dir: Path) -> tuple[bool, list[str], dict]:
    errors: list[str] = []
    if not benchmark_path.exists():
        return False, [f"Không tìm thấy file benchmark: {benchmark_path}"], {}

    records: list[dict] = []
    for line_no, raw in enumerate(benchmark_path.read_text(encoding="utf-8").splitlines(), start=1):
        if not raw.strip():
            continue
        try:
            records.append(json.loads(raw))
        except json.JSONDecodeError as exc:
            errors.append(f"Dòng {line_no}: JSON lỗi ({exc})")
    if errors:
        return False, errors, {}

    if len(records) != 200:
        errors.append(f"Số câu phải là 200, hiện có {len(records)}.")

    catalog = load_doc_chunks(docs_dir)
    seen_ids: set[str] = set()
    seen_questions: set[str] = set()
    cat_counts: Counter[str] = Counter()
    lang_counts: Counter[str] = Counter()
    doc_counts: Counter[str] = Counter()
    mapped_gold_total = 0

    for idx, rec in enumerate(records, start=1):
        qid = rec.get("id", f"<row {idx}>")
        if qid in seen_ids:
            errors.append(f"{qid}: trùng id.")
        seen_ids.add(qid)

        question = str(rec.get("question", "")).strip()
        qnorm = _norm(question)
        if not question:
            errors.append(f"{qid}: câu hỏi rỗng.")
        elif qnorm in seen_questions:
            errors.append(f"{qid}: trùng nội dung câu hỏi.")
        seen_questions.add(qnorm)

        category = rec.get("category")
        if category not in EXPECTED_COUNTS:
            errors.append(f"{qid}: category không hợp lệ '{category}'.")
            continue
        cat_counts[category] += 1

        lang_pair = rec.get("lang_pair")
        if lang_pair not in ALLOWED_LANG_PAIRS:
            errors.append(f"{qid}: lang_pair không hợp lệ '{lang_pair}'.")
        lang_counts[str(lang_pair)] += 1

        answerable = rec.get("answerable")
        gold = rec.get("gold")
        if not isinstance(answerable, bool):
            errors.append(f"{qid}: answerable phải là bool.")
            continue
        if not isinstance(gold, list):
            errors.append(f"{qid}: gold phải là list.")
            continue

        if category == "unanswerable":
            if answerable:
                errors.append(f"{qid}: unanswerable phải có answerable=false.")
            if gold:
                errors.append(f"{qid}: unanswerable phải có gold=[].")
            if lang_pair not in {"unanswerable_in_domain", "unanswerable_out_domain"}:
                errors.append(f"{qid}: unanswerable cần lang_pair in_domain/out_domain.")
            continue

        if not answerable:
            errors.append(f"{qid}: category '{category}' phải có answerable=true.")
        if not str(rec.get("reference_answer", "")).strip():
            errors.append(f"{qid}: thiếu reference_answer.")
        if not gold:
            errors.append(f"{qid}: thiếu gold.")
            continue

        matched_pairs: set[tuple[str, int]] = set()
        matched_docs: set[str] = set()
        for gi, g in enumerate(gold, start=1):
            doc_name = g.get("doc", "")
            page = g.get("page")
            quote = _norm(g.get("quote", ""))
            if doc_name not in catalog:
                errors.append(f"{qid}.gold[{gi}]: không tìm thấy tài liệu '{doc_name}'.")
                continue
            if not isinstance(page, int) or page < 1:
                errors.append(f"{qid}.gold[{gi}]: page không hợp lệ ({page}).")
                continue
            if len(quote) < 12:
                errors.append(f"{qid}.gold[{gi}]: quote quá ngắn (< 12 ký tự).")
                continue
            hits = [
                ch["ord"]
                for ch in catalog[doc_name]
                if ch["page_start"] <= page <= ch["page_end"] and quote in ch["norm"]
            ]
            if not hits:
                errors.append(
                    f"{qid}.gold[{gi}]: không ánh xạ được quote vào chunk nào "
                    f"({doc_name} tr.{page})."
                )
                continue
            mapped_gold_total += 1
            matched_docs.add(doc_name)
            doc_counts[doc_name] += 1
            for ch_ord in hits:
                matched_pairs.add((doc_name, ch_ord))

        if category == "multi_chunk" and len(matched_pairs) < 2:
            errors.append(f"{qid}: multi_chunk phải ánh xạ được ≥ 2 chunk khác nhau.")
        if category == "multi_doc" and len(matched_docs) < 2:
            errors.append(f"{qid}: multi_doc phải có ≥ 2 tài liệu khác nhau.")

    for cat, exp in EXPECTED_COUNTS.items():
        if cat_counts[cat] != exp:
            errors.append(f"Cơ cấu '{cat}': cần {exp}, hiện có {cat_counts[cat]}.")

    stats = {
        "total": len(records),
        "categories": dict(cat_counts),
        "lang_pairs": dict(lang_counts),
        "gold_items_mapped": mapped_gold_total,
        "gold_by_doc": dict(doc_counts),
    }
    return not errors, errors, stats


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Kiểm tra bộ benchmark 200 câu theo chuẩn M2.")
    parser.add_argument(
        "--benchmark",
        type=Path,
        default=Path("eval/private/benchmark_200.jsonl"),
    )
    parser.add_argument("--docs-dir", type=Path, default=Path("eval/private"))
    args = parser.parse_args(argv)

    ok, errors, stats = validate(args.benchmark, args.docs_dir)
    if stats:
        print(json.dumps(stats, ensure_ascii=False, indent=2))
    if not ok:
        print(f"\nKHÔNG ĐẠT ({len(errors)} lỗi):", file=sys.stderr)
        for err in errors[:50]:
            print(" -", err, file=sys.stderr)
        if len(errors) > 50:
            print(f" ... và {len(errors) - 50} lỗi khác.", file=sys.stderr)
        return 1
    print("\nĐẠT 100% chuẩn M2 (200 câu hợp lệ, mọi gold ánh xạ được tới chunk thật).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
