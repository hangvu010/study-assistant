"""Dòng lệnh: nạp, hỏi, hoặc mở cửa sổ."""

from __future__ import annotations

import argparse
import sys

from study_assistant.jobs import AskJob, IngestJob
from study_assistant.jobs_token import CancelToken
from study_assistant.model_manager import ModelManager
from study_assistant.runtime import default_db, embedder_factory, llm_factory
from study_assistant.store import Store


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="study-assistant", description="Trợ lý học tập offline")
    parser.add_argument("--db", default=None, help="File SQLite. Mặc định data/study.sqlite")
    sub = parser.add_subparsers(dest="cmd", required=True)

    ingest = sub.add_parser("ingest", help="Nạp PDF, DOCX hoặc PPTX vào một sổ")
    ingest.add_argument("--notebook", required=True)
    ingest.add_argument("files", nargs="+")

    ask = sub.add_parser("ask", help="Hỏi trong một sổ")
    ask.add_argument("--notebook", required=True)
    ask.add_argument("question")

    sub.add_parser("ui", help="Mở giao diện")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    db_path = args.db or default_db()
    if args.cmd == "ui":
        from study_assistant.ui.main_window import launch

        launch(db_path)
        return 0

    store = Store(db_path)
    manager = ModelManager()
    notebook_id = store.get_or_create_notebook(args.notebook)
    try:
        if args.cmd == "ingest":
            result = IngestJob(store, manager, embedder_factory()).run(
                notebook_id, args.files, CancelToken()
            )
            print(result.detail)
            return 0
        answer = AskJob(store, manager, embedder_factory(), llm_factory()).run(
            notebook_id, args.question, CancelToken()
        )
        print(answer.text)
        for citation in answer.citations:
            print(f"- {citation.name} · {citation.label}")
        return 0
    finally:
        store.close()


if __name__ == "__main__":
    sys.exit(main())
