"""Hai QThread riêng.

Một worker chung sẽ khóa nút Hỏi suốt thời gian nạp PDF. Tách luồng để câu hỏi
chạy song song với việc đọc file. ModelManager vẫn cho phép một model nặng.
"""

from __future__ import annotations

from PySide6.QtCore import QThread, Signal

from study_assistant.jobs import AskJob, IngestJob, JobResult
from study_assistant.jobs_token import CancelToken
from study_assistant.types import Answer


class IngestWorker(QThread):
    succeeded = Signal(object)
    failed = Signal(str)

    def __init__(
        self,
        job: IngestJob,
        notebook_id: int,
        paths: list[str],
        token: CancelToken,
    ) -> None:
        super().__init__()
        self._job = job
        self._notebook_id = notebook_id
        self._paths = paths
        self._token = token

    def run(self) -> None:
        try:
            result: JobResult = self._job.run(self._notebook_id, self._paths, self._token)
            self.succeeded.emit(result)
        except Exception as exc:
            self.failed.emit(str(exc))


class AskWorker(QThread):
    succeeded = Signal(object)
    failed = Signal(str)

    def __init__(self, job: AskJob, notebook_id: int, question: str, token: CancelToken) -> None:
        super().__init__()
        self._job = job
        self._notebook_id = notebook_id
        self._question = question
        self._token = token

    def run(self) -> None:
        try:
            answer: Answer = self._job.run(self._notebook_id, self._question, self._token)
            self.succeeded.emit(answer)
        except Exception as exc:
            self.failed.emit(str(exc))
