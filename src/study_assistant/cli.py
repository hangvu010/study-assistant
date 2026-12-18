"""Chạy app bằng dòng lệnh (không cần giao diện). Dùng để thử nhanh và để test.

Ví dụ:
  python -m study_assistant.cli add  --notebook "Cấu trúc dữ liệu" bai_giang.pdf
  python -m study_assistant.cli ask  --notebook "Cấu trúc dữ liệu" "Ngăn xếp là gì?"
  python -m study_assistant.cli list
"""
import argparse
import sys

from study_assistant import config
from study_assistant.core.model_manager import ModelManager
from study_assistant.ingest.service import ingest_file
from study_assistant.retrieval.pipeline import RAGPipeline
from study_assistant.storage import db


def main(argv: list[str] | None = None) -> int:
    # Ép in ra UTF-8 cho cả stdout và stderr để tiếng Việt không lỗi mã hóa trên Windows cp1252.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(prog="study-assistant-cli")
    sub = parser.add_subparsers(dest="command", required=True)
    p_add = sub.add_parser("add", help="Nạp PDF, DOCX hoặc PPTX vào notebook")
    p_add.add_argument("--notebook", required=True)
    p_add.add_argument("path")
    p_ask = sub.add_parser("ask", help="Hỏi trong một notebook")
    p_ask.add_argument("--notebook", required=True)
    p_ask.add_argument("question")
    sub.add_parser("list", help="Liệt kê notebook và tài liệu")
    args = parser.parse_args(argv)

    conn = db.connect(config.db_path())
    models = ModelManager()

    if args.command == "list":
        for nb_id, name in db.list_notebooks(conn):
            print(f"[{nb_id}] {name}")
            for d in db.list_documents(conn, nb_id):
                print(f"     - {d['title']} ({d['n_pages']} trang, {d['status']})")
        return 0

    if args.command == "add":
        notebook_id = db.create_notebook(conn, args.notebook)
        try:
            result = ingest_file(conn, models, notebook_id, args.path,
                                 progress=lambda pct, msg: print(f"  {pct:3d}% {msg}"))
        except (ValueError, FileNotFoundError) as exc:
            print(f"Lỗi: {exc}", file=sys.stderr)
            return 1
        print(result)
        return 0

    row = conn.execute("SELECT id FROM notebooks WHERE name = ?", (args.notebook,)).fetchone()
    if row is None:
        print(f"Lỗi: không tìm thấy notebook '{args.notebook}'.", file=sys.stderr)
        return 1
    notebook_id = int(row[0])

    pipeline = RAGPipeline(conn, models)
    answer = pipeline.ask(notebook_id, args.question,
                          on_token=lambda t: print(t, end="", flush=True))
    print("\n\n=== Câu trả lời đã kiểm tra ===")
    print(answer.text)
    for src in answer.citations:
        print(f"  [{src.marker}] {src.document_title} – {src.page_label()}")
    if answer.invalid_markers:
        print(f"  (đã loại trích dẫn không có thật: {answer.invalid_markers})")
    print(f"  Thống kê: {answer.stats}")
    models.release_all()
    return 0


if __name__ == "__main__":
    sys.exit(main())
