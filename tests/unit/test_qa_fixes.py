"""Kiểm thử hồi quy cho các lỗi phát hiện trong đợt QA inside-out (BUG-01..BUG-12 & CL6)."""
import json
from pathlib import Path
from unittest.mock import patch

from docx import Document
from pptx import Presentation

from study_assistant import cli
from study_assistant.core.types import Chunk, Hit
from study_assistant.ingest.loaders import load_document
from study_assistant.llm import gpu_plan
from study_assistant.nlp.vi_tokenize import segment
from study_assistant.retrieval.pipeline import RAGPipeline
from study_assistant.storage import db
from study_assistant.study import brief, quiz
from study_assistant.ui.pdf_pane import PdfPane
from study_assistant.ui.workers import AskWorker


def test_bug01_tutor_retrieve_scopes_to_document_id(conn, tmp_path):
    nb = db.create_notebook(conn, "Nb")
    doc_a = db.add_document(conn, nb, "A", "a.pdf", "sha_a", 1)
    doc_b = db.add_document(conn, nb, "B", "b.pdf", "sha_b", 1)
    db.insert_chunks(conn, nb, doc_a, [Chunk("Alpha", 1, 1, 1)], ["alpha"])
    db.insert_chunks(conn, nb, doc_b, [Chunk("Beta", 1, 1, 1)], ["beta"])
    conn.commit()
    db_file = tmp_path / "app.db"
    file_conn = db.connect(db_file)
    nb_f = db.create_notebook(file_conn, "Nb")
    doc_a_f = db.add_document(file_conn, nb_f, "A", "a.pdf", "sha_a", 1)
    file_conn.commit()
    file_conn.close()

    captured = {}

    class FakePipeline:
        def __init__(self, _conn, _models):
            pass

        def retrieve(self, notebook_id, query, document_ids=None):
            captured["notebook_id"] = notebook_id
            captured["query"] = query
            captured["document_ids"] = document_ids
            return [Hit(1, 0.9, 1)], [], []

    worker = AskWorker(db_path=db_file, pipeline_factory=FakePipeline)
    ids = worker._retrieve(doc_a_f, "câu hỏi")
    assert ids == [1]
    assert captured["document_ids"] == [doc_a_f]


def test_bug02_brief_cache_separates_lang_and_rejects_english_drift(conn):
    nb = db.create_notebook(conn, "Nb")
    doc = db.add_document(conn, nb, "T", "t.pdf", "sha", 1)
    db.insert_chunks(
        conn, nb, doc,
        [Chunk("Tài liệu tiếng Việt về ngăn xếp LIFO và hàng đợi FIFO.", 1, 1, 12)],
        [segment("Tài liệu tiếng Việt về ngăn xếp LIFO và hàng đợi FIFO.")],
    )
    conn.commit()
    vi_json = json.dumps({
        "summary": "Tài liệu giải thích nguyên tắc hoạt động của ngăn xếp LIFO và hàng đợi FIFO.",
        "questions": ["Ngăn xếp là gì?", "Hàng đợi là gì?", "So sánh hai cấu trúc?"],
    }, ensure_ascii=False)
    en_json = json.dumps({
        "summary": "This document explains how stacks and queues work in data structures.",
        "questions": ["What is a stack?", "What is a queue?", "How do they differ?"],
    }, ensure_ascii=False)

    res_vi = brief.summarize_document(conn, doc, lambda _p, grammar=None: vi_json, lang="vi")
    res_src = brief.summarize_document(conn, doc, lambda _p, grammar=None: en_json, lang="source")
    assert res_vi is not None and "Tài liệu giải thích" in res_vi["summary"]
    assert res_src is not None and "This document explains" in res_src["summary"]

    # Khi chọn vi mà model trả tiếng Anh thuần thì phải bị từ chối.
    assert brief.build_brief(
        ["MS Project resource calendar works only for work resources."],
        lambda _p, grammar=None: en_json,
        retries=0,
        lang="vi",
    ) is None


def test_cl6_overview_sources_include_headings_across_document(conn):
    nb = db.create_notebook(conn, "Nb")
    doc = db.add_document(conn, nb, "Manual", "m.pdf", "sha", 12)
    chunks = [
        Chunk("Part 1: MS Project UI\nIntro text about UI ribbon and tabs.", 1, 2, 12),
        Chunk("Step 1 − Start Date\nChange start date of project.", 3, 3, 10),
        Chunk("Step 4 − Setting up Resource Calendar\nOnly work resources apply.", 5, 5, 11),
        Chunk("Change File Properties\nSet top-level metadata.", 7, 7, 8),
        Chunk("Build Task List\nUse WBS to define tasks.", 8, 8, 9),
        Chunk("Create Milestones\nA milestone has zero duration.", 12, 12, 9),
        Chunk("Switching Task − Manual to Automatic\nConvert task mode.", 19, 20, 10),
    ]
    db.insert_chunks(conn, nb, doc, chunks, [segment(c.text) for c in chunks])
    conn.commit()

    rag = RAGPipeline(conn, models=None)
    sources = rag._overview_sources(nb)
    combined = "\n".join(s.text for s in sources)
    assert "Part 1: MS Project UI" in combined
    assert "Step 4 − Setting up Resource Calendar" in combined
    assert "Create Milestones" in combined
    assert "Switching Task − Manual to Automatic" in combined
    assert len(sources) <= 5


def test_bug05_bug06_docx_pptx_nfc_tables_and_notes(tmp_path):
    docx_path = tmp_path / "t.docx"
    wdoc = Document()
    wdoc.add_heading("Chương 1", level=1)
    wdoc.add_paragraph("Kie\u0302\u0309m thu\u031b\u0309 NFC")  # NFD
    tbl = wdoc.add_table(rows=2, cols=2)
    tbl.cell(0, 0).text = "Khóa"
    tbl.cell(0, 1).text = "TABLE_DOCX_99"
    wdoc.save(docx_path)
    dpages, _ = load_document(docx_path)
    dtext = "\n".join(p.text for p in dpages)
    assert "Kiểm thử NFC" in dtext
    assert "TABLE_DOCX_99" in dtext

    pptx_path = tmp_path / "t.pptx"
    prs = Presentation()
    s1 = prs.slides.add_slide(prs.slide_layouts[1])
    s1.shapes.title.text = "Tie\u0302\u0301ng Vie\u0323\u0302t"  # NFD
    s1.placeholders[1].text = "Nội dung slide"
    s1.notes_slide.notes_text_frame.text = "NOTES_PPTX_88"
    tshape = s1.shapes.add_table(1, 2, 100, 100, 4000000, 1000000)
    tshape.table.cell(0, 0).text = "TABLE_PPTX_77"
    prs.save(pptx_path)
    ppages, _ = load_document(pptx_path)
    ptext = "\n".join(p.text for p in ppages)
    assert "Tiếng Việt" in ptext
    assert "TABLE_PPTX_77" in ptext
    assert "NOTES_PPTX_88" in ptext


def test_bug07_bug08_quiz_explanation_and_grounded_newline():
    assert quiz.grounded("LIFO và hàng đợi", ["Ngăn xếp LIFO\nvà hàng đợi FIFO."]) is True
    assert "B" not in quiz.clean_explanation("Do đó, đáp án đúng là B.")
    assert "B" not in quiz.clean_explanation("Đáp án B đúng vì nó vào sau ra trước.")
    assert "C" not in quiz.clean_explanation("Chọn C là chính xác.")


def test_bug04_quiz_and_cards_attach_chunk_id():
    chunks = ["Ngăn xếp hoạt động theo nguyên tắc vào sau ra trước (LIFO) trong bộ nhớ máy tính."]
    qraw = json.dumps({
        "question": "Ngăn xếp hoạt động theo nguyên tắc nào?",
        "choices": ["LIFO", "FIFO", "Ngẫu nhiên", "Đệ quy"],
        "answer": 0,
        "explanation": "Phần tử vào sau sẽ được lấy ra trước.",
        "citation": "vào sau ra trước (LIFO)",
    }, ensure_ascii=False)
    items = quiz.build_quiz(chunks, 1, lambda _p, grammar=None: qraw, chunk_ids=[42])
    assert items and items[0]["chunk_id"] == 42

    craw = json.dumps({
        "front": "Ngăn xếp",
        "back": "Cấu trúc hoạt động theo nguyên tắc vào sau ra trước.",
        "citation": "vào sau ra trước (LIFO)",
    }, ensure_ascii=False)
    cards = quiz.build_cards(chunks, 1, lambda _p, grammar=None: craw, chunk_ids=[42])
    assert cards and cards[0]["chunk_id"] == 42


def test_bug09_bug10_cli_ask_missing_notebook_and_add_bad_ext(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("SA_DATA_DIR", str(tmp_path))
    monkeypatch.setattr("study_assistant.config.DATA_DIR", tmp_path)
    rc = cli.main(["ask", "--notebook", "KhongTonTai", "Xin chào"])
    assert rc == 1
    c = db.connect(tmp_path / "app.db")
    assert db.list_notebooks(c) == []
    c.close()

    bad = tmp_path / "note.txt"
    bad.write_text("hi", encoding="utf-8")
    rc2 = cli.main(["add", "--notebook", "Test", str(bad)])
    assert rc2 == 1
    err = capsys.readouterr().err
    assert "Chưa đọc được đuôi" in err


def test_bug11_cpu_override_skips_vulkan_probe(monkeypatch):
    monkeypatch.setattr(gpu_plan, "_CACHED", None)
    monkeypatch.setenv("SA_VK_DEVICE", "cpu")
    with patch.object(gpu_plan, "probe_vulkan_log", side_effect=AssertionError("should not probe")):
        plan = gpu_plan.resolve_runtime_plan()
    assert plan.backend == "cpu"
    assert plan.n_gpu_layers == 0
    monkeypatch.setattr(gpu_plan, "_CACHED", None)


def test_bug12_pdf_pane_cleans_old_temp_dir(qtbot, sample_pdf):
    import tempfile

    from PySide6.QtPdf import QPdfDocument

    temp_root = Path(tempfile.gettempdir())
    before = {p.name for p in temp_root.glob("sa-pdf-*")}
    pane = PdfPane()
    qtbot.addWidget(pane)
    pane.open_at(str(sample_pdf), 1, "Ngăn xếp")
    assert pane._document.error() == QPdfDocument.Error.None_
    assert pane._document.pageCount() == 4
    assert not pane._view.isHidden()
    assert pane._note.isHidden()
    pane.open_at(str(sample_pdf), 2, "Hàng đợi")
    assert pane._document.error() == QPdfDocument.Error.None_
    assert pane._document.pageCount() == 4
    assert not pane._view.isHidden()
    assert pane._note.isHidden()
    after = {p.name for p in temp_root.glob("sa-pdf-*")}
    assert after - before == set()
    pane.cleanup_temp()
    assert pane._buffer is None


def test_bug04_ui_study_source_and_flashcard_sm2(qtbot, tmp_path):
    from study_assistant.ui.main_window import MainWindow

    db_file = tmp_path / "ui_study.db"
    c = db.connect(db_file)
    nb = db.create_notebook(c, "Nb")
    doc = db.add_document(c, nb, "Doc", "missing.pdf", "sha", 2)
    cids = db.insert_chunks(
        c, nb, doc,
        [Chunk("Ngăn xếp hoạt động theo nguyên tắc vào sau ra trước (LIFO).", 2, 2, 12)],
        [segment("Ngăn xếp hoạt động theo nguyên tắc vào sau ra trước (LIFO).")],
    )
    db.save_study_set(c, doc, "cards", [{
        "front": "Ngăn xếp",
        "back": "Cấu trúc LIFO.",
        "citation": "vào sau ra trước (LIFO)",
        "chunk_id": cids[0],
    }])
    c.close()

    win = MainWindow(db_path=db_file, warmup=False)
    qtbot.addWidget(win)
    win.documents.setCurrentRow(0)
    win.show_view("cards")
    assert not win.study_pane.card_source_btn.isHidden()
    win.study_pane.flip_btn.click()
    win.study_pane.rate_buttons[2][1].click()  # q=5 (Nhớ)
    assert "ôn lại sau 1 ngày" in win.study_pane.rate_status.text()

    row = win.conn.execute("SELECT interval, reps FROM srs_items").fetchone()
    assert row["interval"] == 1 and row["reps"] == 1

    win.study_pane.card_source_btn.click()
    assert "vào sau ra trước" in win.pdf_pane._note.toPlainText()
    win.close()
