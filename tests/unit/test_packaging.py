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
