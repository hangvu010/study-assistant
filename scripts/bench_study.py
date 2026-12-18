"""Đo quiz và flashcard sinh được bao nhiêu mục thật, mất bao lâu. Cần model thật.

Chạy:  python scripts/bench_study.py [--pdf tests/fixtures/vi_sample.pdf] [--n 4 10] [--runs 1]
Dùng CSDL tạm. Mỗi (loại, N) chạy --runs lần; in số mục hợp lệ, số lần gọi model và giây.
Ghi eval/results/study_<tên máy>.json. Số trong file là số đo thật, không ước lượng.
"""
import argparse
import json
import platform
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

# Console Windows mặc định cp1252 không in được tiếng Việt; luôn in UTF-8.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

from study_assistant.core.model_manager import ModelManager
from study_assistant.ingest.service import ingest_file
from study_assistant.storage import db
from study_assistant.study.quiz import build_cards, build_quiz


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", default=str(ROOT / "tests" / "fixtures" / "vi_sample.pdf"))
    parser.add_argument("--n", type=int, nargs="+", default=[4, 10])
    parser.add_argument("--runs", type=int, default=1)
    args = parser.parse_args()

    tmp = Path(tempfile.mkdtemp(prefix="sa-bench-study-"))
    conn = db.connect(tmp / "app.db")
    models = ModelManager()
    notebook = db.create_notebook(conn, "bench")
    result = ingest_file(conn, models, notebook, args.pdf, faiss_dir=tmp / "faiss")
    chunks = db.chunk_texts(conn, result["document_id"], limit=None)

    def complete(prompt, grammar=None):
        with models.hold():
            text, _ = models.get_llm().generate(prompt, max_tokens=450, grammar=grammar)
        return text

    with models.hold():
        models.get_llm().generate("Xin chào", max_tokens=1)   # khởi động, không tính giờ
    rows = []
    for kind, build in (("quiz", build_quiz), ("cards", build_cards)):
        for n in args.n:
            for run in range(1, args.runs + 1):
                stats: dict = {}
                start = time.perf_counter()
                items = build(chunks, n, complete, stats=stats)
                seconds = round(time.perf_counter() - start, 1)
                row = {"kind": kind, "requested": n, "valid": len(items or []),
                       "model_calls": stats.get("attempts"), "seconds": seconds, "run": run,
                       "chunks_in_document": len(chunks)}
                rows.append(row)
                print(row, flush=True)
    out = ROOT / "eval" / "results" / f"study_{platform.node()}.json"
    out.write_text(json.dumps({"pdf": Path(args.pdf).name, "machine": platform.platform(),
                               "rows": rows}, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Đã ghi", out)
    models.release_all()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
