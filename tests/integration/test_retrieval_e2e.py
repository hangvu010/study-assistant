"""Kiểm tra phần TÌM KIẾM trên PDF mẫu (cần model e5, không cần LLM)."""
import pytest

from study_assistant.core.model_manager import ModelManager
from study_assistant.ingest.service import ingest_pdf
from study_assistant.retrieval.pipeline import RAGPipeline
from study_assistant.storage import db
from tests.conftest import HAS_E5, load_benchmark

pytestmark = [pytest.mark.model, pytest.mark.skipif(not HAS_E5, reason="chưa tải e5-small")]


@pytest.fixture(scope="module")
def setup(tmp_path_factory):
    from tests.conftest import FIXTURES
    tmp = tmp_path_factory.mktemp("rag")
    conn = db.connect(tmp / "app.db")
    models = ModelManager()
    nb_a = db.create_notebook(conn, "Cấu trúc dữ liệu")
    nb_b = db.create_notebook(conn, "Sinh học")
    ingest_pdf(conn, models, nb_a, FIXTURES / "vi_sample.pdf", faiss_dir=tmp)
    ingest_pdf(conn, models, nb_b, FIXTURES / "vi_bio.pdf", faiss_dir=tmp)
    yield conn, models, nb_a, nb_b, tmp
    models.release_all()


def test_ingest_status_and_duplicate(setup):
    conn, models, nb_a, _, tmp = setup
    docs = db.list_documents(conn, nb_a)
    assert len(docs) == 1 and docs[0]["status"] == "indexed" and docs[0]["n_pages"] == 4
    assert db.count_chunks(conn, nb_a) > 0
    from tests.conftest import FIXTURES
    again = ingest_pdf(conn, models, nb_a, FIXTURES / "vi_sample.pdf", faiss_dir=tmp)
    assert again["skipped"] is True


def test_gold_page_in_top5(setup):
    conn, models, nb_a, _, tmp = setup
    rag = RAGPipeline(conn, models, faiss_dir=tmp)
    found = 0
    for q in [q for q in load_benchmark() if q["answerable"]]:
        fused, _, _ = rag.retrieve(nb_a, q["question"])
        pages = [db.get_sources(conn, [h.chunk_id])[h.chunk_id].page_start for h in fused]
        found += q["gold_page"] in pages[:5]
        assert len(fused) <= 5
    assert found == 10


def test_notebook_b_never_returned_in_a(setup):
    conn, models, nb_a, nb_b, tmp = setup
    rag = RAGPipeline(conn, models, faiss_dir=tmp)
    b_ids = {r[0] for r in conn.execute("SELECT id FROM chunks WHERE notebook_id = ?", (nb_b,))}
    fused, bm25, dense = rag.retrieve(nb_a, "Quang hợp ở thực vật tạo ra những chất gì?")
    assert not ({h.chunk_id for h in fused + bm25 + dense} & b_ids)
