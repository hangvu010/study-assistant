# -*- mode: python ; coding: utf-8 -*-
"""Cấu hình PyInstaller chế độ onedir cho Study Assistant (model để ngoài exe)."""
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs

ROOT = Path(SPECPATH).resolve().parent
SRC = ROOT / "src" / "study_assistant"

datas = [
    (str(SRC / "storage" / "migrations" / "0001_init.sql"), "study_assistant/storage/migrations"),
    (str(SRC / "ui" / "icons"), "study_assistant/ui/icons"),
]
binaries = []

for pkg in ("llama_cpp", "faiss", "underthesea", "pymupdf"):
    try:
        datas += collect_data_files(pkg)
    except Exception:
        pass
    try:
        binaries += collect_dynamic_libs(pkg)
    except Exception:
        pass

hiddenimports = [
    "llama_cpp",
    "faiss",
    "underthesea",
    "sentence_transformers",
    "pymupdf",
    "docx",
    "pptx",
]

a = Analysis(
    [str(SRC / "__main__.py")],
    pathex=[str(ROOT / "src")],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["pytest", "ruff", "torch.utils.tensorboard"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="StudyAssistant",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="StudyAssistant",
)
