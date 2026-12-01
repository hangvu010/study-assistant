"""Chạy Qwen3-1.7B (file GGUF) bằng llama.cpp qua thư viện llama-cpp-python.

VÌ SAO llama.cpp: chạy được model đã nén 4-bit (Q4_K_M, ~1,1 GB) trên CPU hoặc GPU yếu,
không cần internet, không cần server. GGUF là định dạng file model của llama.cpp.
VÌ SAO "stream": in từng chữ ra ngay khi model sinh, người dùng thấy app đang chạy
thay vì nhìn màn hình đứng yên 20 giây.
"""
import threading
import time
from collections.abc import Callable
from pathlib import Path

from study_assistant import config


class LlamaEngine:
    def __init__(self, model_path: Path = config.LLM_PATH, n_ctx: int = config.N_CTX,
                 n_gpu_layers: int = config.N_GPU_LAYERS):
        from llama_cpp import Llama  # import muộn: chỉ nạp thư viện khi thật sự cần LLM
        if not Path(model_path).exists():
            raise FileNotFoundError(f"Không thấy model LLM: {model_path}. Chạy scripts/download_models.py")
        self.llm = Llama(model_path=str(model_path), n_ctx=n_ctx, n_gpu_layers=n_gpu_layers,
                         verbose=False)

    def count_tokens(self, text: str) -> int:
        """Đếm token theo tokenizer của Qwen (khác tokenizer của e5!)."""
        return len(self.llm.tokenize(text.encode("utf-8"), add_bos=False, special=True))

    def generate(self, prompt: str, on_token: Callable[[str], None] | None = None,
                 cancel: threading.Event | None = None,
                 max_tokens: int = config.MAX_ANSWER_TOKENS) -> tuple[str, dict]:
        start = time.perf_counter()
        first_token_ms = None
        parts = []
        stream = self.llm.create_completion(
            prompt, max_tokens=max_tokens, temperature=config.TEMPERATURE, top_p=config.TOP_P,
            top_k=config.TOP_K, presence_penalty=config.PRESENCE_PENALTY,
            stop=["<|im_end|>"], stream=True,
        )
        for piece in stream:
            token = piece["choices"][0]["text"]
            if first_token_ms is None:
                first_token_ms = (time.perf_counter() - start) * 1000
            parts.append(token)
            if on_token:
                on_token(token)
            if cancel is not None and cancel.is_set():
                break  # người dùng bấm huỷ
        text = "".join(parts)
        stats = {
            "prompt_tokens": self.count_tokens(prompt),
            "answer_tokens": self.count_tokens(text),
            "first_token_ms": round(first_token_ms or 0),
            "total_ms": round((time.perf_counter() - start) * 1000),
        }
        return text, stats

    def close(self) -> None:
        self.llm.close()
