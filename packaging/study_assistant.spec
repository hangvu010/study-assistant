# -*- mode: python ; coding: utf-8 -*-
"""Cấu hình PyInstaller chế độ onedir cho Study Assistant (model để ngoài exe)."""
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs, copy_metadata

ROOT = Path(SPECPATH).resolve().parent
SRC = ROOT / "src" / "study_assistant"

datas = [
    (str(SRC / "storage" / "migrations" / "0001_init.sql"), "study_assistant/storage/migrations"),
    (str(SRC / "ui" / "icons"), "study_assistant/ui/icons"),
]
binaries = []

for pkg in (
    "llama_cpp",
    "faiss",
    "underthesea",
    "underthesea_core",
    "pymupdf",
    "sentence_transformers",
    "transformers",
):
    try:
        pkg_datas = collect_data_files(pkg)
        if pkg == "underthesea":
            # Bỏ thư mục tài nguyên tùy chọn để tránh tạo namespace package rỗng gây lỗi optional_imports.
            pkg_datas = [
                item for item in pkg_datas
                if not item[1].replace("\\", "/").startswith(("underthesea/agent", "underthesea/address"))
            ]
        datas += pkg_datas
    except Exception:
        pass
    try:
        binaries += collect_dynamic_libs(pkg)
    except Exception:
        pass

for dist_name in (
    "tqdm",
    "regex",
    "requests",
    "packaging",
    "filelock",
    "numpy",
    "tokenizers",
    "huggingface-hub",
    "safetensors",
    "torch",
    "pyyaml",
    "transformers",
    "sentence-transformers",
    "underthesea",
):
    try:
        datas += copy_metadata(dist_name)
    except Exception:
        pass

hiddenimports = [
    "llama_cpp",
    "faiss",
    "underthesea",
    "underthesea.pipeline.word_tokenize",
    "sklearn_crfsuite",
    "pycrfsuite",
    "sentence_transformers",
    "sentence_transformers.models",
    "transformers.models.bert",
    "transformers.models.bert.modeling_bert",
    "transformers.models.xlm_roberta",
    "transformers.models.xlm_roberta.tokenization_xlm_roberta_fast",
    "pymupdf",
    "docx",
    "pptx",
    "PySide6.QtPdf",
    "PySide6.QtPdfWidgets",
    "PySide6.QtSvg",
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
