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


def test_pipeline_accepts_strong_bm25_when_dense_is_moderate(conn, tmp_path):
    from contextlib import nullcontext

    from study_assistant.core.types import Hit
    from study_assistant.retrieval.pipeline import RAGPipeline
    from study_assistant.storage import db

    class _FakeLLM:
        def count_tokens(self, text: str) -> int:
            return len(text.split())

        def generate(self, prompt: str, on_token=None, cancel=None):
            return "Click Change Working Time [1].", {"total_ms": 12}

    class _FakeModels:
        def hold(self):
            return nullcontext()

        def get_llm(self):
            return _FakeLLM()

    nb = db.create_notebook(conn, "MS Project")
    doc = db.add_document(conn, nb, "Tutorial", "tut.pdf", "sha1", 2, "pdf")
    cid = conn.execute(
        "INSERT INTO chunks(notebook_id, document_id, ord, text, text_seg, page_start, page_end, n_tokens)"
        " VALUES (?, ?, 0, 'Click Change Working Time to add exceptions.', 'click', 4, 4, 8)",
        (nb, doc),
    ).lastrowid
    conn.commit()

    pipeline = RAGPipeline(conn, _FakeModels(), faiss_dir=tmp_path, min_dense_score=0.75)
    pipeline.retrieve = lambda _nb, _q: (
        [Hit(cid, 0.03, 1)],
        [Hit(cid, 3.0, 1)],
        [Hit(cid, 0.71, 1)],
    )
    ans = pipeline.ask(nb, "Làm sao thêm ngoại lệ vào lịch?")
    assert not ans.refused
    assert len(ans.citations) == 1
    assert ans.citations[0].chunk_id == cid


def test_pipeline_handles_overview_question_without_refusal(conn, tmp_path):
    from contextlib import nullcontext

    from study_assistant.core.types import Hit
    from study_assistant.retrieval.pipeline import RAGPipeline
    from study_assistant.storage import db

    class _FakeLLM:
        def __init__(self):
            self.prompts = []

        def count_tokens(self, text: str) -> int:
            return len(text.split())

        def generate(self, prompt: str, on_token=None, cancel=None):
            self.prompts.append(prompt)
            return "Tài liệu gồm các phần mở đầu và lập lịch [1].", {"total_ms": 15}

    llm = _FakeLLM()

    class _FakeModels:
        def hold(self):
            return nullcontext()

        def get_llm(self):
            return llm

    nb = db.create_notebook(conn, "MS Project")
    doc = db.add_document(conn, nb, "Tutorial", "tut.pdf", "sha2", 5, "pdf")
    cids = []
    for i in range(6):
        cids.append(
            conn.execute(
                "INSERT INTO chunks(notebook_id, document_id, ord, text, text_seg,"
                " page_start, page_end, n_tokens)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, 8)",
                (nb, doc, i, f"Part {i + 1}: nội dung phần {i + 1}.", f"part_{i}", i + 1, i + 1),
            ).lastrowid
        )
    conn.commit()

    pipeline = RAGPipeline(conn, _FakeModels(), faiss_dir=tmp_path)
    pipeline.retrieve = lambda _nb, _q: (
        [Hit(cids[0], 0.01, 1)],
        [],
        [Hit(cids[0], 0.50, 1)],
    )
    ans = pipeline.ask(nb, "chỉ mục")
    assert not ans.refused
    assert len(llm.prompts) == 1
    assert "Part 1:" in llm.prompts[0]
    assert "Part 6:" in llm.prompts[0]


def test_pipeline_filters_by_selected_document_ids(conn, tmp_path):
    from contextlib import nullcontext

    import numpy as np

    from study_assistant.core.types import Chunk
    from study_assistant.index import faiss_store
    from study_assistant.nlp.vi_tokenize import segment
    from study_assistant.retrieval.pipeline import RAGPipeline
    from study_assistant.storage import db

    class _FakeEmbedder:
        def encode_query(self, _text: str):
            return np.array([1.0, 0.0, 0.0], dtype=np.float32)

    class _FakeLLM:
        def count_tokens(self, text: str) -> int:
            return len(text.split())

        def generate(self, prompt: str, on_token=None, cancel=None):
            return "Ngăn xếp là LIFO [1].", {"total_ms": 10}

    class _FakeModels:
        def hold(self):
            return nullcontext()

        def get_embedder(self):
            return _FakeEmbedder()

        def get_llm(self):
            return _FakeLLM()

    nb = db.create_notebook(conn, "CTDL")
    doc1 = db.add_document(conn, nb, "Doc 1", "d1.pdf", "s1", 1, "pdf")
    doc2 = db.add_document(conn, nb, "Doc 2", "d2.pdf", "s2", 1, "pdf")
    c1 = db.insert_chunks(
        conn, nb, doc1, [Chunk("Ngăn xếp LIFO", 1, 1, 3)], [segment("Ngăn xếp LIFO")],
    )[0]
    c2 = db.insert_chunks(
        conn, nb, doc2, [Chunk("Hàng đợi FIFO", 1, 1, 3)], [segment("Hàng đợi FIFO")],
    )[0]
    conn.commit()
    vecs = np.array([[0.9, 0.0, 0.0], [0.95, 0.0, 0.0]], dtype=np.float32)
    faiss_store.add(tmp_path, nb, [c1, c2], vecs)

    pipeline = RAGPipeline(conn, _FakeModels(), faiss_dir=tmp_path)
    fused, bm25, dense = pipeline.retrieve(nb, "Ngăn xếp Hàng đợi", document_ids=[doc1])
    assert {h.chunk_id for h in fused + bm25 + dense} == {c1}
    ans_empty = pipeline.ask(nb, "Ngăn xếp là gì?", document_ids=[])
    assert ans_empty.refused
    assert "chọn nguồn" in ans_empty.text.casefold()


def test_pipeline_uses_recent_history_for_followup_question(conn, tmp_path):
    from contextlib import nullcontext

    from study_assistant.core.types import Hit
    from study_assistant.retrieval.pipeline import RAGPipeline
    from study_assistant.storage import db

    seen_queries = []
    seen_prompts = []

    class _FakeLLM:
        def count_tokens(self, text: str) -> int:
            return len(text.split())

        def generate(self, prompt: str, on_token=None, cancel=None):
            seen_prompts.append(prompt)
            return "Ví dụ của ngăn xếp là chồng đĩa [1].", {"total_ms": 10}

    class _FakeModels:
        def hold(self):
            return nullcontext()

        def get_llm(self):
            return _FakeLLM()

    nb = db.create_notebook(conn, "CTDL")
    doc = db.add_document(conn, nb, "Bài 1", "b1.pdf", "s1", 1, "pdf")
    cid = conn.execute(
        "INSERT INTO chunks(notebook_id, document_id, ord, text, text_seg, page_start, page_end, n_tokens)"
        " VALUES (?, ?, 0, 'Ngăn xếp giống chồng đĩa.', 'ngan_xep', 1, 1, 6)",
        (nb, doc),
    ).lastrowid
    db.add_message(conn, nb, "user", "Ngăn xếp hoạt động theo nguyên tắc nào?", [])
    db.add_message(conn, nb, "assistant", "Ngăn xếp hoạt động theo nguyên tắc LIFO [1].", [])

    pipeline = RAGPipeline(conn, _FakeModels(), faiss_dir=tmp_path)

    def fake_retrieve(_nb, q, document_ids=None):
        seen_queries.append(q)
        return [Hit(cid, 0.9, 1)], [], [Hit(cid, 0.9, 1)]

    pipeline.retrieve = fake_retrieve
    ans = pipeline.ask(nb, "Ví dụ của nó là gì?")
    assert not ans.refused
    assert "Ngăn xếp" in seen_queries[0]
    assert "Ngăn xếp hoạt động theo nguyên tắc nào?" in seen_prompts[0]


def test_pure_refusal_drops_trailing_markers():
    ans = validate("Không tìm thấy thông tin này trong tài liệu của notebook. [5]", _sources())
    assert ans.refused
    assert ans.text == config.REFUSAL_TEXT
    assert ans.citations == []


def test_partial_refusal_keeps_cited_information():
    raw = "Không tìm thấy thông tin về 5G, nhưng GSM 900 dùng 890–915 MHz [1]."
    ans = validate(raw, _sources())
    assert not ans.refused
    assert [s.marker for s in ans.citations] == [1]


def test_followup_detection_does_not_match_numbered_example():
    from study_assistant.retrieval.pipeline import is_followup_question

    assert not is_followup_question("Nêu đầy đủ các dữ kiện của Ví dụ 1")
    assert is_followup_question("Cho ví dụ thêm đi")
    assert is_followup_question("Ví dụ của nó là gì?")
