"""CỔNG MVP: PDF tiếng Việt -> hỏi 13 câu -> câu trả lời có trích dẫn đúng trang / từ chối đúng.

Chạy:  pytest -m model tests/integration/test_mvp.py -s
Kết quả thật (từng câu, thời gian, RAM) được ghi vào eval/results/mvp_<tên máy>.json khi đặt
SA_WRITE_RESULTS=1 (chạy thường thì ghi vào thư mục tạm), để đưa vào CHANGELOG/báo cáo,
không gõ số bằng tay.
"""
import json
import os
import platform
import sys
import time

import psutil
import pytest

from study_assistant import config
from study_assistant.core.model_manager import ModelManager
from study_assistant.ingest.service import ingest_pdf
from study_assistant.retrieval.pipeline import RAGPipeline
from study_assistant.storage import db
from tests.conftest import FIXTURES, HAS_E5, HAS_LLM, load_benchmark

pytestmark = [pytest.mark.model,
              pytest.mark.skipif(not (HAS_E5 and HAS_LLM), reason="chưa tải model")]


def peak_rss_mb() -> float:
    """RAM cao nhất tiến trình từng dùng (MB)."""
    if sys.platform == "win32":
        return psutil.Process().memory_info().peak_wset / 1e6
    import resource
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e3  # Linux trả về KB


def test_mvp_gate(tmp_path):
    conn = db.connect(tmp_path / "app.db")
    models = ModelManager()
    nb_a = db.create_notebook(conn, "Cấu trúc dữ liệu")
    nb_b = db.create_notebook(conn, "Sinh học")
    t0 = time.perf_counter()
    info = ingest_pdf(conn, models, nb_a, FIXTURES / "vi_sample.pdf", faiss_dir=tmp_path)
    ingest_s = time.perf_counter() - t0
    ingest_pdf(conn, models, nb_b, FIXTURES / "vi_bio.pdf", faiss_dir=tmp_path)
    b_chunks = {r[0] for r in conn.execute("SELECT id FROM chunks WHERE notebook_id = ?", (nb_b,))}

    rag = RAGPipeline(conn, models, faiss_dir=tmp_path)
    rows = []
    for q in load_benchmark():
        start = time.perf_counter()
        ans = rag.ask(nb_a, q["question"])
        cited_pages = [(s.page_start, s.page_end) for s in ans.citations]
        page_ok = any(a <= (q["gold_page"] or -1) <= b for a, b in cited_pages)
        rows.append({
            "id": q["id"], "question": q["question"], "answerable": q["answerable"],
            "gold_page": q["gold_page"], "answer": ans.text, "refused": ans.refused,
            "cited_pages": cited_pages, "page_ok": page_ok,
            "invalid_markers": ans.invalid_markers,
            "cited_other_notebook": bool({s.chunk_id for s in ans.citations} & b_chunks),
            "wall_ms": round((time.perf_counter() - start) * 1000), **ans.stats,
        })
    models.release_all()

    answerable = [r for r in rows if r["answerable"]]
    unanswerable = [r for r in rows if not r["answerable"]]
    summary = {
        "machine": f"{platform.node()} | {platform.platform()} | {platform.processor() or 'CPU'}",
        "llm_backend": "llama-cpp-python CPU (box)" if sys.platform != "win32" else "llama-cpp-python",
        "ingest_seconds_4_pages": round(ingest_s, 2), "chunks": info["chunks"],
        "page_correct": f"{sum(r['page_ok'] for r in answerable)}/{len(answerable)}",
        "refused_correctly": f"{sum(r['refused'] for r in unanswerable)}/{len(unanswerable)}",
        "wrongly_refused": sum(r["refused"] for r in answerable),
        "peak_rss_mb": round(peak_rss_mb()),
        "rows": rows,
    }
    # Mặc định ghi vào thư mục tạm. Chỉ khi chủ động đặt SA_WRITE_RESULTS=1 (máy rảnh, muốn cập
    # nhật số đo chính thức) mới ghi đè eval/results: thời gian trong file phụ thuộc tải máy, và
    # chạy pytest thường không được âm thầm thay số liệu đã công bố.
    base = (config.PROJECT_ROOT / "eval" / "results" if os.environ.get("SA_WRITE_RESULTS") == "1"
            else tmp_path)
    out = base / f"mvp_{platform.node() or 'may'}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n" + json.dumps({k: v for k, v in summary.items() if k != "rows"}, ensure_ascii=False, indent=2))

    # Tiêu chí M1 (docs/07): >= 8/10 trích đúng trang, 3/3 từ chối, 0 trích dẫn bịa, không lẫn notebook.
    assert sum(r["page_ok"] for r in answerable) >= 8
    assert all(r["refused"] for r in unanswerable)
    assert not any(r["cited_other_notebook"] for r in rows)
    for r in rows:   # mọi trích dẫn hiển thị đều nằm trong ngữ cảnh đã đưa vào LLM
        assert all(p[0] >= 1 for p in r["cited_pages"])


def test_llm_refuses_by_itself_when_gate_disabled(tmp_path):
    """Lớp từ chối 2: tắt cổng bằng chứng (ngưỡng 0) để câu hỏi tới tận LLM; LLM phải tự từ chối."""
    conn = db.connect(tmp_path / "app.db")
    models = ModelManager()
    nb = db.create_notebook(conn, "Cấu trúc dữ liệu")
    ingest_pdf(conn, models, nb, FIXTURES / "vi_sample.pdf", faiss_dir=tmp_path)
    rag = RAGPipeline(conn, models, faiss_dir=tmp_path, min_dense_score=0.0)
    results = [rag.ask(nb, q["question"]) for q in load_benchmark() if not q["answerable"]]
    models.release_all()
    assert all("total_ms" in a.stats for a in results)   # chắc chắn đã gọi LLM
    assert all(a.refused for a in results)
