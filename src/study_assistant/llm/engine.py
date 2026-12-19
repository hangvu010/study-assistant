"""Chạy Qwen3-4B (mặc định, file GGUF Q4_K_M ~2,5 GB) bằng llama.cpp qua thư viện llama-cpp-python.

VÌ SAO llama.cpp: chạy được model đã nén 4-bit (Q4_K_M) trên GPU yếu hoặc CPU,
không cần internet, không cần server. GGUF là định dạng file model của llama.cpp.
Có thể đổi sang Qwen3-1.7B-Q4_K_M (~1,1 GB) qua biến môi trường SA_LLM_PATH.
VÌ SAO "stream": in từng chữ ra ngay khi model sinh, người dùng thấy app đang chạy
thay vì nhìn màn hình đứng yên 20 giây.
"""
import threading
import time
from collections.abc import Callable
from pathlib import Path

from study_assistant import config
from study_assistant.llm.gpu_plan import apply_plan, open_with_cpu_fallback, resolve_runtime_plan

_GRAMMARS: dict[str, object] = {}


def _compile_grammar(text: str):
    """Biên dịch GBNF một lần rồi nhớ lại (biên dịch lặp mỗi lần gọi là tốn thời gian)."""
    if text not in _GRAMMARS:
        from llama_cpp import LlamaGrammar
        _GRAMMARS[text] = LlamaGrammar.from_string(text, verbose=False)
    return _GRAMMARS[text]


class LlamaEngine:
    def __init__(self, model_path: Path = config.LLM_PATH, n_ctx: int = config.N_CTX,
                 n_gpu_layers: int | None = None):
        try:
            from llama_cpp import Llama  # import muộn: chỉ nạp thư viện khi thật sự cần LLM
        except OSError as exc:
            raise RuntimeError(
                "Không nạp được llama-cpp-python. Bản Vulkan cần vulkan-1.dll từ driver. "
                "Nếu thiếu, gỡ bản đó và cài requirements/cpu.txt. Chi tiết: " + str(exc)
            ) from exc
        if not Path(model_path).exists():
            raise FileNotFoundError(f"Không thấy model LLM: {model_path}. Chạy scripts/download_models.py")
        # Gán thiết bị trước llama_backend_init(), tức là trước lệnh Llama() đầu tiên.
        self.plan = resolve_runtime_plan()
        apply_plan(self.plan)
        layers = self.plan.n_gpu_layers if n_gpu_layers is None else n_gpu_layers
        if self.plan.backend == "cpu":
            layers = 0

        def factory(n_layers: int):
            return Llama(model_path=str(model_path), n_ctx=n_ctx, n_gpu_layers=n_layers,
                         verbose=False)

        self.llm, self.fell_back_to_cpu = open_with_cpu_fallback(factory, layers)

    def count_tokens(self, text: str) -> int:
        """Đếm token theo tokenizer của Qwen (khác tokenizer của e5!)."""
        return len(self.llm.tokenize(text.encode("utf-8"), add_bos=False, special=True))

    def generate(self, prompt: str, on_token: Callable[[str], None] | None = None,
                 cancel: threading.Event | None = None,
                 max_tokens: int = config.MAX_ANSWER_TOKENS,
                 grammar: str | None = None) -> tuple[str, dict]:
        """grammar: văn bản GBNF. Có thì model chỉ sinh được chuỗi khớp ngữ pháp (JSON đúng lược đồ)."""
        start = time.perf_counter()
        first_token_ms = None
        parts = []
        stream = self.llm.create_completion(
            prompt, max_tokens=max_tokens, temperature=config.TEMPERATURE, top_p=config.TOP_P,
            top_k=config.TOP_K, presence_penalty=config.PRESENCE_PENALTY,
            stop=["<|im_end|>"], stream=True,
            grammar=_compile_grammar(grammar) if grammar else None,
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
