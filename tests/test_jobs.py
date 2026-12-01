import threading

from study_assistant.embed import HashEmbedder
from study_assistant.jobs import AskJob, IngestJob
from study_assistant.jobs_token import CancelToken
from study_assistant.llm import ScriptedLLM
from study_assistant.loaders import load_document
from study_assistant.model_manager import ModelManager
from study_assistant.pipeline import ingest_paths
from study_assistant.store import Store
from tests.support import write_pdf


def test_huy_nap_khong_ghi_file(tmp_path):
    store = Store(tmp_path / "s.sqlite")
    notebook = store.create_notebook("Môn")
    path = write_pdf(tmp_path / "a.pdf", ["Nội dung RSA."])
    token = CancelToken()
    token.cancel()
    result = IngestJob(store, ModelManager(), lambda: HashEmbedder()).run(notebook, [path], token)
    assert result.cancelled
    assert store.list_documents(notebook) == []
    store.close()


def test_hoi_trong_luc_dang_nap(tmp_path):
    store = Store(tmp_path / "s.sqlite")
    notebook = store.create_notebook("Môn")
    ready = write_pdf(tmp_path / "san.pdf", ["RSA là thuật toán mật mã khóa công khai."])
    ingest_paths(store, notebook, [ready], ModelManager(), lambda: HashEmbedder())

    blocked = write_pdf(tmp_path / "cham.pdf", ["Tài liệu nạp chậm."])
    entered = threading.Event()
    release = threading.Event()

    def slow_loader(path):
        if "cham" in str(path):
            entered.set()
            assert release.wait(3)
        return load_document(path)

    ingest_result = {}

    def run_ingest():
        ingest_result["value"] = IngestJob(
            store, ModelManager(), lambda: HashEmbedder(), loader=slow_loader
        ).run(notebook, [blocked], CancelToken())

    ask_result = {}

    def run_ask():
        ask_result["value"] = AskJob(
            store,
            ModelManager(),
            lambda: HashEmbedder(),
            lambda: ScriptedLLM("Có RSA trong tài liệu."),
        ).run(notebook, "RSA là gì?", CancelToken())

    ingest_thread = threading.Thread(target=run_ingest)
    ingest_thread.start()
    assert entered.wait(3)
    ask_thread = threading.Thread(target=run_ask)
    ask_thread.start()
    ask_thread.join(timeout=3)
    assert not ask_thread.is_alive()
    assert ask_result["value"].cancelled is False
    assert any(item.page == 1 for item in ask_result["value"].citations)
    release.set()
    ingest_thread.join(timeout=3)
    assert ingest_result["value"].cancelled is False
    store.close()
