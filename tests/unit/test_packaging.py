import sys

from study_assistant import config


def test_app_root_uses_executable_dir_when_frozen(monkeypatch, tmp_path):
    exe_dir = tmp_path / "dist"
    exe_dir.mkdir()
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(exe_dir / "StudyAssistant.exe"))
    assert config.app_root() == exe_dir


def test_app_root_uses_repo_root_in_dev_mode(monkeypatch):
    monkeypatch.setattr(sys, "frozen", False, raising=False)
    assert config.app_root() == config.PROJECT_ROOT


def test_pyinstaller_spec_and_build_script_exist():
    root = config.app_root()
    spec = root / "packaging" / "study_assistant.spec"
    script = root / "scripts" / "build_exe.py"
    assert spec.is_file()
    assert script.is_file()
    spec_text = spec.read_text(encoding="utf-8")
    assert "0001_init.sql" in spec_text
    assert "icons" in spec_text
    assert "models/" not in spec_text and "models\\" not in spec_text


def test_probe_vulkan_log_uses_internal_flag_when_frozen(monkeypatch):
    import subprocess
    from types import SimpleNamespace

    from study_assistant.llm import gpu_plan

    seen = {}

    def fake_run(cmd, **kwargs):
        seen["cmd"] = cmd
        seen["kwargs"] = kwargs
        return SimpleNamespace(stderr="ggml_vulkan: 0 = GTX 1650 | uma: 0", stdout="")

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(subprocess, "run", fake_run)
    out = gpu_plan.probe_vulkan_log()
    assert seen["cmd"] == [sys.executable, "--probe-vulkan"]
    assert "GTX 1650" in out


def test_crashlog_qt_handler_handles_none_stderr(monkeypatch, tmp_path):
    from PySide6.QtCore import QtMsgType

    from study_assistant import crashlog

    monkeypatch.setattr(sys, "stderr", None)
    crashlog.install(tmp_path)
    try:
        handler = crashlog._state["qt_handler"]
        handler(QtMsgType.QtWarningMsg, None, "test frozen warning")
    finally:
        crashlog.uninstall()
    log_text = (tmp_path / "crash.log").read_text(encoding="utf-8")
    assert "test frozen warning" in log_text
