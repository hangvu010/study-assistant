"""Một model nặng trong RAM tại một thời điểm.

Máy mục tiêu: Windows 11, 8 GB RAM, GTX 1650 4 GB. e5-small và Qwen3-1.7B
Q4 cùng lúc với Qt dễ vượt RAM. ModelManager nhả model cũ trước khi tải model mới.
"""

from __future__ import annotations

import gc
import threading
from collections.abc import Callable
from typing import Any


class ModelManager:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._name: str | None = None
        self._model: Any = None

    @property
    def loaded_name(self) -> str | None:
        return self._name

    def use(self, name: str, factory: Callable[[], Any]) -> _Hold:
        return _Hold(self, name, factory)

    def _acquire(self, name: str, factory: Callable[[], Any]) -> Any:
        self._lock.acquire()
        if self._name != name:
            self._drop()
            self._model = factory()
            self._name = name
        return self._model

    def _release_lock(self) -> None:
        self._lock.release()

    def _drop(self) -> None:
        model = self._model
        self._model = None
        self._name = None
        if model is not None and hasattr(model, "close"):
            model.close()
        del model
        gc.collect()


class _Hold:
    def __init__(self, manager: ModelManager, name: str, factory: Callable[[], Any]) -> None:
        self._manager = manager
        self._name = name
        self._factory = factory
        self._model: Any = None

    def __enter__(self) -> Any:
        self._model = self._manager._acquire(self._name, self._factory)
        return self._model

    def __exit__(self, exc_type, exc, tb) -> None:
        self._model = None
        self._manager._release_lock()
