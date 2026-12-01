from study_assistant.embed import HashEmbedder
from study_assistant.jobs_token import CancelToken
from study_assistant.llm import ScriptedLLM
from study_assistant.model_manager import ModelManager
from study_assistant.store import Store
from study_assistant.types import Citation
from study_assistant.ui.main_window import MainWindow
from study_assistant.ui.pdf_pane import PdfPane, qt_page_index
from study_assistant.ui.workers import AskWorker, IngestWorker
from tests.support import write_pdf


def test_hai_worker_khac_lop():
    assert AskWorker is not IngestWorker


def test_qt_page_dem_tu_0():
    assert qt_page_index(1) == 0
    assert qt_page_index(2) == 1


def test_pdf_pane_nhay_toi_trang(qapp, tmp_path):
    path = write_pdf(tmp_path / "hai.pdf", ["Trang một.", "Trang hai có RSA."])
    pane = PdfPane()
    pane.open_at(str(path), 2)
    assert pane.current_page_index() == 1


def test_mo_trich_dan_pdf(qapp, tmp_path):
    path = write_pdf(tmp_path / "hai.pdf", ["Trang một.", "Trang hai có RSA."])
    store = Store(tmp_path / "s.sqlite")
    window = MainWindow(
        store,
        ModelManager(),
        lambda: HashEmbedder(),
        lambda: ScriptedLLM(),
    )
    window.open_citation(
        Citation(
            chunk_id=1,
            path=str(path),
            name=path.name,
            kind="pdf",
            page=2,
            label="trang 2",
            quote="RSA",
        )
    )
    assert window.pdf_pane.current_page_index() == 1
    assert "trang 2" in window.quote_view.toPlainText()
    store.close()


def test_nut_huy_bat_ca_hai_co(qapp, tmp_path):
    store = Store(tmp_path / "s.sqlite")
    window = MainWindow(store, ModelManager(), lambda: HashEmbedder(), lambda: ScriptedLLM())
    window._ingest_token = CancelToken()
    window._ask_token = CancelToken()
    window._ingest_running = True
    window._ask_running = True
    window.cancel_work()
    assert window._ingest_token.cancelled
    assert window._ask_token.cancelled
    store.close()


def test_hoi_khong_bi_khoa_khi_dang_nap(qapp, tmp_path):
    store = Store(tmp_path / "s.sqlite")
    window = MainWindow(store, ModelManager(), lambda: HashEmbedder(), lambda: ScriptedLLM())
    window._ingest_running = True
    assert window.ask_button.isEnabled()
    store.close()
