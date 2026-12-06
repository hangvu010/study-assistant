"""Nhật ký sự cố: ghi header, lỗi Python, lỗi luồng, cảnh báo Qt, và crash cấp C."""
import subprocess
import sys
import textwrap
import threading

import pytest

from study_assistant import crashlog


@pytest.fixture
def log(tmp_path):
    path = crashlog.install(tmp_path / "logs")
    # Móc cũ của pytest-qt/pytest sẽ coi lỗi cố ý này là test hỏng. Thay bằng hàm rỗng.
    crashlog._state["old_excepthook"] = lambda *args: None
    crashlog._state["old_thread_hook"] = lambda args: None
    yield path
    crashlog.uninstall()


def test_install_creates_logs_folder_and_header(log):
    assert log.parent.name == "logs" and log.exists()
    assert "Bắt đầu" in log.read_text(encoding="utf-8")


def test_uncaught_exception_is_logged(log):
    try:
        raise ValueError("lỗi thử")
    except ValueError:
        crashlog.sys.excepthook(*sys.exc_info())
    text = log.read_text(encoding="utf-8")
    assert "Lỗi Python không bắt" in text and "ValueError: lỗi thử" in text


def test_thread_exception_is_logged(log):
    def boom():
        raise RuntimeError("luồng hỏng")

    thread = threading.Thread(target=boom, name="luong-thu")
    thread.start()
    thread.join()
    text = log.read_text(encoding="utf-8")
    assert "luong-thu" in text and "luồng hỏng" in text


def test_qt_warning_logged_once(log):
    from PySide6.QtCore import (
        QMessageLogger,  # noqa: F401
        qWarning,
    )

    qWarning("cảnh báo thử")
    qWarning("cảnh báo thử")
    assert log.read_text(encoding="utf-8").count("cảnh báo thử") == 1


def test_note_and_clean_exit_marker(tmp_path):
    path = crashlog.install(tmp_path)
    crashlog.note("đã khởi động model")
    crashlog.uninstall()
    text = path.read_text(encoding="utf-8")
    assert "đã khởi động model" in text and "Kết thúc bình thường" in text


def test_hard_crash_leaves_python_stack(tmp_path):
    """Giết tiến trình bằng abort (như llama.cpp hay Qt làm): file log phải có stack Python."""
    code = textwrap.dedent(f"""
        import os, sys
        sys.path.insert(0, {str(crashlog.__file__.rsplit('/', 2)[0])!r})
        from pathlib import Path
        from study_assistant import crashlog
        crashlog.install(Path({str(tmp_path)!r}))
        def chet_o_day():
            os.abort()
        chet_o_day()
    """)
    result = subprocess.run([sys.executable, "-c", code], check=False, capture_output=True, timeout=60)
    assert result.returncode != 0
    text = (tmp_path / "crash.log").read_text(encoding="utf-8")
    assert "Fatal Python error" in text and "chet_o_day" in text
    assert "Kết thúc bình thường" not in text


def test_old_log_rotates(tmp_path):
    folder = tmp_path / "l"
    folder.mkdir()
    (folder / "crash.log").write_text("x" * (crashlog.MAX_BYTES + 10))
    crashlog.install(folder)
    crashlog.uninstall()
    assert (folder / "crash.log.1").exists()
