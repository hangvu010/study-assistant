from study_assistant import config
from study_assistant.core.types import Source
from study_assistant.llm.citations import validate
from study_assistant.nlp.token_counter import word_counter
from study_assistant.retrieval.context import build_context


def _sources(n=5):
    return [Source(k, 100 + k, "Bài giảng", k, k + (1 if k == 2 else 0), f"đoạn {k}") for k in range(1, n + 1)]


def test_invalid_marker_is_dropped():
    ans = validate("Ngăn xếp là LIFO [1]. Hàng đợi là FIFO [9].", _sources())
    assert [s.marker for s in ans.citations] == [1]
    assert ans.invalid_markers == [9]
    assert "[9]" not in ans.text


def test_page_comes_from_metadata_not_from_llm_text():
    ans = validate("Theo trang 99 của sách [2].", _sources())
    assert ans.citations[0].chunk_id == 102
    assert ans.citations[0].page_label() == "trang 2–3"  # từ dữ liệu chunk, không phải "99"


def test_various_marker_formats():
    ans = validate("A [Nguồn 3]. B [1, 4]. C [nguồn 5; nguồn 7].", _sources())
    assert [s.marker for s in ans.citations] == [3, 1, 4, 5]
    assert ans.invalid_markers == [7]


def test_refusal_detected():
    ans = validate(f"{config.REFUSAL_TEXT}", _sources())
    assert ans.refused and ans.citations == []


def test_answer_without_citation_gets_warning():
    ans = validate("Ngăn xếp là LIFO.", _sources())
    assert not ans.refused
    assert ans.stats["warning"] == "Câu trả lời chưa được dẫn nguồn."


def test_leftover_think_block_removed():
    ans = validate("<think>\nnháp\n</think>\n\nĐáp án [1].", _sources())
    assert ans.text == "Đáp án [1]."


def test_context_respects_budget_and_numbers_sources():
    srcs = [Source(0, i, "Tài liệu", i, i, " ".join(["chữ"] * 40)) for i in range(1, 6)]
    text, used = build_context(srcs, word_counter, budget=100)
    assert word_counter(text) <= 100
    assert [s.marker for s in used] == [1, 2]          # chỉ vừa 2 đoạn đầu (mỗi đoạn ~46 chữ)
    assert "[Nguồn 1] (Tài liệu – trang 1)" in text


def test_pipeline_falls_back_to_retrieved_sources_when_llm_omits_markers(conn, tmp_path):
    from contextlib import nullcontext

    from study_assistant.core.types import Hit
    from study_assistant.retrieval.pipeline import RAGPipeline
    from study_assistant.storage import db

    class _FakeLLM:
        def count_tokens(self, text: str) -> int:
            return len(text.split())

        def generate(self, prompt: str, on_token=None, cancel=None):
            return "Ngăn xếp là LIFO.", {"total_ms": 10}

    class _FakeModels:
        def hold(self):
            return nullcontext()

        def get_llm(self):
            return _FakeLLM()

    nb = db.create_notebook(conn, "CTDL")
    doc = db.add_document(conn, nb, "Bài giảng", "bai.pdf", "sha", 2, "pdf")
    cid = conn.execute(
        "INSERT INTO chunks(notebook_id, document_id, ord, text, text_seg, page_start, page_end, n_tokens)"
        " VALUES (?, ?, 0, 'Ngăn xếp hoạt động theo nguyên tắc LIFO.', 'ngan_xep', 1, 1, 8)",
        (nb, doc),
    ).lastrowid
    conn.commit()

    pipeline = RAGPipeline(conn, _FakeModels(), faiss_dir=tmp_path)
    pipeline.retrieve = lambda _nb, _q: ([Hit(cid, 0.9, 1)], [], [Hit(cid, 0.9, 1)])
    ans = pipeline.ask(nb, "Ngăn xếp là gì?")
    assert not ans.refused
    assert len(ans.citations) >= 1
    assert ans.citations[0].chunk_id == cid
    assert ans.stats.get("fallback_citations") is True
    assert ans.stats.get("warning") == "Câu trả lời chưa được dẫn nguồn."
