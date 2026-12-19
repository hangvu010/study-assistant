from study_assistant.core.types import Chunk
from study_assistant.index import fts
from study_assistant.nlp.vi_tokenize import segment, to_fts_query
from study_assistant.storage import db


def _add(conn, notebook_name, texts):
    nb = db.create_notebook(conn, notebook_name)
    doc = db.add_document(conn, nb, notebook_name, "x.pdf", notebook_name, 1)
    chunks = [Chunk(t, 1, 1, len(t.split())) for t in texts]
    ids = db.insert_chunks(conn, nb, doc, chunks, [segment(t) for t in texts])
    conn.commit()
    return nb, ids


def test_segment_joins_words():
    assert "thuật_toán" in segment("Thuật toán sắp xếp")


def test_diacritics_are_kept(conn):
    # "ma", "mà", "má" là 3 từ khác nhau; FTS5 mặc định sẽ coi là một.
    nb, ids = _add(conn, "A", ["Con ma trong truyện cổ tích", "Mà thôi bỏ qua", "Má em đi chợ"])
    hits = fts.search(conn, nb, "má")
    assert [h.chunk_id for h in hits] == [ids[2]]


def test_query_ranks_right_chunk_first(conn):
    nb, ids = _add(conn, "A", [
        "Ngăn xếp hoạt động theo nguyên tắc vào sau ra trước.",
        "Thuật toán sắp xếp nhanh chọn một phần tử làm chốt.",
        "Hàng đợi hoạt động theo nguyên tắc vào trước ra trước.",
    ])
    hits = fts.search(conn, nb, "thuật toán sắp xếp")
    assert hits[0].chunk_id == ids[1]


def test_notebooks_are_separated(conn):
    nb_a, ids_a = _add(conn, "A", ["Quang hợp tạo ra khí oxi."])
    nb_b, ids_b = _add(conn, "B", ["Quang hợp diễn ra ở lục lạp."])
    assert [h.chunk_id for h in fts.search(conn, nb_a, "quang hợp")] == ids_a
    assert [h.chunk_id for h in fts.search(conn, nb_b, "quang hợp")] == ids_b


def test_special_characters_do_not_break_query(conn):
    nb, _ = _add(conn, "A", ["Ngôn ngữ C có con trỏ."])
    for q in ['C++ là gì?', '"ngoặc kép', 'a*b (c) - d: e', 'NOT AND OR', '???']:
        fts.search(conn, nb, q)  # không được ném lỗi cú pháp FTS5
    assert to_fts_query("???") == ""


def test_deleting_document_removes_from_fts(conn):
    nb, _ids = _add(conn, "A", ["Cây nhị phân tìm kiếm"])
    conn.execute("DELETE FROM documents")
    conn.commit()
    assert fts.search(conn, nb, "nhị phân") == []


def test_contextual_search_blocks_cross_lingual_boilerplate_noise(conn):
    # Kho chunk tiếng Anh: 10 đoạn nhắc "MS Project" / "2013" chung chung,
    # nhưng đoạn chuẩn về Resource Calendar lại đi thẳng vào "For Calendar" và "work resources".
    texts = [
        f"MS Project 2013 task section {i} explains general scheduling steps." for i in range(9)
    ] + [
        "Step 4 − Setting up Resource Calendar. Resource Calendar can only be applied to work resources. Click For Calendar drop-down box."
    ]
    nb, ids = _add(conn, "Tutorial 1 (UI)", texts)
    res_chunk_id = ids[-1]

    # Câu hỏi tiếng Việt chỉ dính tên nền "MS Project 2013" -> BM25 phải bị tắt để không dìm Dense #1.
    hits_no_kw, weight_no_kw = fts.contextual_search(
        conn,
        nb,
        "Lịch tài nguyên trong MS Project 2013 áp dụng cho những loại tài nguyên nào?",
    )
    assert hits_no_kw == []
    assert weight_no_kw == 0.0

    # Câu hỏi tiếng Việt có chứa thuật ngữ chuyên biệt hiếm "For Calendar" -> vẫn tìm trúng đoạn đích.
    hits_with_kw, weight_with_kw = fts.contextual_search(
        conn,
        nb,
        "Hộp chọn For Calendar trong MS Project 2013 dùng để làm gì?",
    )
    assert weight_with_kw > 0.0
    assert [h.chunk_id for h in hits_with_kw] == [res_chunk_id]


def test_contextual_search_preserves_same_language_bm25(conn):
    nb, ids = _add(conn, "A", [
        "Tài liệu học tập giới thiệu chung về lập trình.",
        "Thuật toán quicksort chọn chốt để phân hoạch mảng.",
        "Hàng đợi là cấu trúc FIFO.",
    ])
    hits, weight = fts.contextual_search(conn, nb, "Thuật toán quicksort hoạt động thế nào?")
    assert weight == 1.0
    assert hits[0].chunk_id == ids[1]


def test_phrase_search_matches_exact_numbered_label(conn):
    nb, ids = _add(conn, "VT", [
        "Ví dụ: Tiếng nói được gửi đi trên kênh lưu lượng TCH.",
        "Ví dụ 1: Hệ thống làm việc tại tần số 3,8 GHz, công suất 0,4 W.",
        "Ví dụ 2: Vệ tinh địa tĩnh có EIRP 34 dBw, cách trạm thu 39420 km.",
    ])
    hits = fts.phrase_search(conn, nb, "Nêu đầy đủ các dữ kiện của Ví dụ 1")
    assert [h.chunk_id for h in hits] == [ids[1]]
    assert fts.phrase_search(conn, nb, "Ngăn xếp là gì?") == []
