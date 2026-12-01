import pytest

from study_assistant.ui.main_window import MainWindow
from study_assistant.ui.pdf_pane import PdfPane, qt_page_index
from study_assistant.ui.workers import AskWorker, IngestWorker

pytestmark = pytest.mark.ui


def test_qt_page_index_is_zero_based():
    assert qt_page_index(1) == 0
    assert qt_page_index(2) == 1


def test_pdf_pane_opens_requested_page(qtbot, sample_pdf):
    pane = PdfPane()
    qtbot.addWidget(pane)
    pane.open_at(str(sample_pdf), 2)
    assert pane.current_page_index() == 1


def test_default_window_uses_two_workers(qtbot, tmp_path):
    window = MainWindow(db_path=tmp_path / "app.db", warmup=False)
    qtbot.addWidget(window)
    assert isinstance(window.ingest_worker, IngestWorker)
    assert isinstance(window.ask_worker, AskWorker)
    assert window.ingest_thread is not window.ask_thread
    assert window.ask_btn.isEnabled()
    window.add_pdf_btn.setEnabled(False)  # giả đang nạp
    assert window.ask_btn.isEnabled()
    window.close()
