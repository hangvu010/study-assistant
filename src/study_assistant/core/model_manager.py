"""Quản lý việc nạp / giải phóng model. Quy tắc: tại một thời điểm chỉ có MỘT model "nặng".

VÌ SAO: máy có 8 GB RAM và GPU 4 GB. Qwen3-1.7B đã chiếm ~1,1 GB file + bộ nhớ đệm;
nếu lỡ nạp thêm Qwen3-4B hay một embedding lớn cùng lúc thì máy hết bộ nhớ và treo.
Gom việc nạp model về một chỗ thì chỉ cần kiểm tra quy tắc ở đây.

"Nặng" = LLM (và sau này: embedding lớn, reranker). e5-small chỉ ~120 triệu tham số
nên được coi là "nhẹ", được phép ở cạnh LLM (xem docs/02-kien-truc.md mục 4).
"""
import gc
import threading
from collections.abc import Callable
from contextlib import contextmanager


def _load_llm():
    from study_assistant.llm.engine import LlamaEngine
    return LlamaEngine()


def _load_embedder():
    from study_assistant.index.embedder import E5Embedder
    return E5Embedder()


class ModelManager:
    def __init__(self, loaders: dict[str, tuple[Callable[[], object], bool]] | None = None):
        # loaders: tên -> (hàm nạp, có nặng không). Test truyền hàm nạp giả để khỏi cần model thật.
        self._loaders = loaders or {
            "llm": (_load_llm, True),
            "embedding": (_load_embedder, False),
        }
        self._loaded: dict[str, object] = {}
        # RLock: luồng nạp và luồng hỏi cùng gọi get(); llama.cpp không chịu được hai lời gọi song song.
        self._lock = threading.RLock()

    @contextmanager
    def hold(self):
        """Giữ khóa suốt một lần embed hoặc một lần sinh chữ."""
        self._lock.acquire()
        try:
            yield
        finally:
            self._lock.release()

    def get(self, name: str):
        """Trả về model đã nạp; chưa nạp thì nạp. Nếu là model nặng: giải phóng model nặng khác trước."""
        with self._lock:
            if name in self._loaded:
                return self._loaded[name]
            loader, heavy = self._loaders[name]
            if heavy:
                for other in list(self._loaded):
                    if self._loaders[other][1]:
                        self.release(other)
            self._loaded[name] = loader()
            return self._loaded[name]

    def release(self, name: str) -> None:
        with self._lock:
            self._release_unlocked(name)

    def _release_unlocked(self, name: str) -> None:
        model = self._loaded.pop(name, None)
        if model is not None and hasattr(model, "close"):
            model.close()
        del model
        gc.collect()  # nhắc Python dọn bộ nhớ ngay, không đợi

    def release_all(self) -> None:
        for name in list(self._loaded):
            self.release(name)

    def loaded(self) -> list[str]:
        return list(self._loaded)

    def get_llm(self):
        return self.get("llm")

    def get_embedder(self):
        return self.get("embedding")
