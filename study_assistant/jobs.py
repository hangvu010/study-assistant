"""Công việc nạp và hỏi, không phụ thuộc Qt để test được trên luồng thường."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from study_assistant.jobs_token import CancelToken
from study_assistant.model_manager import ModelManager
from study_assistant.pipeline import ask, ingest_paths
from study_assistant.store import Store
from study_assistant.types import Answer


@dataclass(frozen=True)
class JobResult:
    cancelled: bool
    detail: str


class IngestJob:
    def __init__(
        self,
        store: Store,
        manager: ModelManager,
        embedder_factory: Callable[[], object] | None,
        loader: Callable | None = None,
    ) -> None:
        self.store = store
        self.manager = manager
        self.embedder_factory = embedder_factory
        self.loader = loader

    def run(self, notebook_id: int, paths: list[str | Path], token: CancelToken) -> JobResult:
        kwargs = {}
        if self.loader is not None:
            kwargs["loader"] = self.loader
        outcome = ingest_paths(
            self.store,
            notebook_id,
            paths,
            self.manager,
            self.embedder_factory,
            token=token,
            **kwargs,
        )
        if outcome["cancelled"]:
            return JobResult(True, "Đã hủy nạp tài liệu.")
        return JobResult(False, f"Đã nạp {outcome['documents']} tài liệu.")


class AskJob:
    def __init__(
        self,
        store: Store,
        manager: ModelManager,
        embedder_factory: Callable[[], object] | None,
        llm_factory: Callable[[], object] | None,
    ) -> None:
        self.store = store
        self.manager = manager
        self.embedder_factory = embedder_factory
        self.llm_factory = llm_factory

    def run(self, notebook_id: int, question: str, token: CancelToken) -> Answer:
        return ask(
            self.store,
            notebook_id,
            question,
            self.manager,
            self.embedder_factory,
            self.llm_factory,
            token=token,
        )
