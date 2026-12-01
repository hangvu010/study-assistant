"""Qwen3-1.7B Q4_K_M qua llama-cpp-python. Thinking tắt vì sinh viên cần câu trả lời, không cần chuỗi suy nghĩ."""

from __future__ import annotations

import re

_THINK = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)


def strip_think(text: str) -> str:
    """Một số bản GGUF vẫn in <think> dù template đã tắt. Khối đó không phải câu trả lời."""
    return _THINK.sub("", text).strip()


class QwenLlama:
    def __init__(self, model_path: str, n_ctx: int = 2048, n_gpu_layers: int = 0) -> None:
        from llama_cpp import Llama

        # n_gpu_layers mặc định 0: card 4 GB đang vẽ desktop, đẩy layer lên GPU dễ hết VRAM.
        # Đặt STUDY_N_GPU_LAYERS nếu muốn thử trên GTX 1650.
        self._llm = Llama(
            model_path=model_path,
            n_ctx=n_ctx,
            n_gpu_layers=n_gpu_layers,
            verbose=False,
        )

    def complete(self, messages: list[dict[str, str]]) -> str:
        kwargs = {"messages": messages, "temperature": 0.2, "max_tokens": 512}
        try:
            # enable_thinking là tham số của chat template Qwen3, không phải cờ tự đặt.
            result = self._llm.create_chat_completion(
                **kwargs,
                chat_template_kwargs={"enable_thinking": False},
            )
        except TypeError:
            result = self._llm.create_chat_completion(**kwargs)
        content = result["choices"][0]["message"].get("content") or ""
        return strip_think(content)

    def close(self) -> None:
        self._llm = None


class ScriptedLLM:
    """LLM giả cho test. Không gọi mạng."""

    def __init__(self, text: str = "Mình trả lời dựa trên đoạn trích.") -> None:
        self.text = text
        self.prompts: list[list[dict[str, str]]] = []

    def complete(self, messages: list[dict[str, str]]) -> str:
        self.prompts.append(messages)
        return self.text

    def close(self) -> None:
        return None
