import pytest
from PySide6.QtCore import QSettings

from study_assistant.ui.main_window import MainWindow
from study_assistant.ui.theme import apply_theme
from study_assistant.ui.workers import BackendWorker

pytestmark = pytest.mark.ui


class _Models:
    def release_all(self):
        pass


@pytest.fixture
def theme_window(qtbot, tmp_path):
    QSettings("study-assistant", "study-assistant").remove("theme")
    worker = BackendWorker(db_path=tmp_path / "app.db", models=_Models(), pipeline_factory=lambda *a: None)
    window = MainWindow(worker=worker, db_path=tmp_path / "app.db", warmup=False)
    qtbot.addWidget(window)
    yield window
    window.close()
    QSettings("study-assistant", "study-assistant").remove("theme")


def test_dark_stylesheet_and_toggle(theme_window):
    assert "background: #f7f4ef" in theme_window.styleSheet()
    apply_theme(theme_window, "dark")
    theme_window._theme = "dark"
    assert "background: #1c1917" in theme_window.styleSheet()
    theme_window.theme_btn.click()
    assert "background: #f7f4ef" in theme_window.styleSheet()
    assert QSettings("study-assistant", "study-assistant").value("theme") == "light"
