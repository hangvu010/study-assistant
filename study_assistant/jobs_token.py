"""Cờ hủy dùng chung cho luồng nạp và luồng hỏi. UI chỉ cần gọi cancel()."""

from __future__ import annotations

import threading


class CancelToken:
    def __init__(self) -> None:
        self._flag = threading.Event()

    def cancel(self) -> None:
        self._flag.set()

    @property
    def cancelled(self) -> bool:
        return self._flag.is_set()
