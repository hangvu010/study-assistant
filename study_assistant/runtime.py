"""Chọn model thật nếu đã cài. Thiếu model thì vẫn tìm BM25, không bịa câu của LLM."""

from __future__ import annotations

import os
from pathlib import Path


def embedder_factory():
    # Import lớp E5 không kéo torch. sentence-transformers mới là gói nặng.
    try:
        import sentence_transformers  # noqa: F401
    except ImportError:
        return None

    def factory():
        from study_assistant.embed import E5Embedder

        return E5Embedder()

    return factory


def llm_factory():
    model_path = os.environ.get("STUDY_LLM_PATH", "")
    if not model_path:
        default = Path("models") / "Qwen3-1.7B-Q4_K_M.gguf"
        if default.is_file():
            model_path = str(default)
    if not model_path or not Path(model_path).is_file():
        return None
    try:
        import llama_cpp  # noqa: F401
    except ImportError:
        return None
    n_gpu = int(os.environ.get("STUDY_N_GPU_LAYERS", "0"))

    def factory(path: str = model_path, layers: int = n_gpu):
        from study_assistant.llm import QwenLlama

        return QwenLlama(path, n_gpu_layers=layers)

    return factory


def default_db() -> Path:
    raw = os.environ.get("STUDY_DB", "")
    if raw:
        return Path(raw)
    return Path("data") / "study.sqlite"
