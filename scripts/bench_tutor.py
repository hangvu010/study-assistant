"""Chạy một buổi "Học cùng trợ lý" với model thật, người học giả trả lời tự động. Cần model.

Chạy:  python scripts/bench_tutor.py [--pdf tests/fixtures/vi_sample.pdf] [--goal "..."]
Người học giả: pha Đo trả lời đúng câu 1, sai các câu sau; Dạy trả lời đúng; Luyện bấm Không biết.
In từng pha: số lần gọi model, số lần ra JSON hợp lệ, giây. Ghi eval/results/tutor_<máy>.json.
Số trong file là số đo thật, không ước lượng.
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
from study_assistant.retrieval.pipeline import RAGPipeline
from study_assistant.storage import db
from study_assistant.tutor.machine import Tutor
from study_assistant.ui.workers import TUTOR_MAX_TOKENS


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", default=str(ROOT / "tests" / "fixtures" / "vi_sample.pdf"))
    parser.add_argument("--goal", default="")
    args = parser.parse_args()

    tmp = Path(tempfile.mkdtemp(prefix="sa-bench-tutor-"))
    conn = db.connect(tmp / "app.db")
    models = ModelManager()
    notebook = db.create_notebook(conn, "bench")
    doc = ingest_file(conn, models, notebook, args.pdf, faiss_dir=tmp / "faiss")["document_id"]
    calls = {"total": 0}

    def complete(prompt, grammar=None):
        calls["total"] += 1
        with models.hold():
            text, _ = models.get_llm().generate(prompt, max_tokens=TUTOR_MAX_TOKENS,
                                                grammar=grammar)
        return text

    pipeline = RAGPipeline(conn, models, faiss_dir=tmp / "faiss")

    def retrieve(document_id, query):
        return [hit.chunk_id for hit in pipeline.retrieve(notebook, query)[0]]

    with models.hold():
        models.get_llm().generate("Xin chào", max_tokens=1)      # khởi động, không tính giờ
    tutor = Tutor(conn, complete, retrieve, on_step=lambda t: print(" ", t, flush=True))
    rows = []

    def timed(label, action):
        before, start = calls["total"], time.perf_counter()
        snap = action()
        row = {"step": label, "phase_after": snap["phase"], "model_calls": calls["total"] - before,
               "seconds": round(time.perf_counter() - start, 1)}
        rows.append(row)
        print(row, flush=True)
        return snap

    snap = timed("start", lambda: tutor.start(doc, args.goal))
    concepts = [c["name"] for c in tutor.concepts]
    probes = snap["total"] if snap["phase"] == "probe" else 0
    first = True
    while snap["phase"] == "probe":
        right = tutor.questions[tutor.index]["answer"]
        tutor.answer(right if first else (right + 1) % 4)
        first = False
        snap = tutor.next()
    plan = [{k: item[k] for k in ("name", "level", "selected")} for item in snap.get("plan", [])]
    snap = timed("confirm_plan", lambda: tutor.confirm_plan(None))
    lessons, checks = [], 0
    while snap["phase"] == "teach":
        if snap["lesson"]:
            lessons.append({"name": snap["lesson"]["name"], "retry": snap["lesson"]["retry"],
                            "explanation": snap["lesson"]["explanation"],
                            "citation": snap["lesson"]["citation"]})
        if snap["question"]:
            checks += 1
            tutor.answer(tutor.questions[tutor.index]["answer"])
        snap = timed("teach_next", tutor.next)
    practice = snap["total"] if snap["phase"] == "practice" else 0
    while snap["phase"] == "practice":
        tutor.answer(None)
        snap = tutor.next()
    result = {"pdf": Path(args.pdf).name, "machine": platform.platform(), "goal": args.goal,
              "concepts": concepts, "probe_questions": probes, "plan": plan,
              "lessons": lessons, "check_questions": checks, "practice_items": practice,
              "final_phase": snap["phase"], "model_calls": calls["total"],
              "seconds_total": round(sum(r["seconds"] for r in rows), 1), "steps": rows,
              "notice": snap.get("notice", "")}
    out = ROOT / "eval" / "results" / f"tutor_{platform.node()}.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k not in ("steps", "lessons")},
                     ensure_ascii=False, indent=1))
    print("Đã ghi", out)
    models.release_all()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
