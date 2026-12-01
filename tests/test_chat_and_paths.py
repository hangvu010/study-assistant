from study_assistant.paths import normalize_path
from study_assistant.store import Store
from study_assistant.types import Citation


def test_lich_su_theo_so(tmp_path):
    store = Store(tmp_path / "s.sqlite")
    first = store.create_notebook("Một")
    second = store.create_notebook("Hai")
    citation = Citation(1, "a.pdf", "a.pdf", "pdf", 2, "trang 2", "đoạn")
    store.add_message(first, "user", "Câu ở sổ một", [])
    store.add_message(first, "assistant", "Trả lời sổ một", [citation])
    store.add_message(second, "user", "Câu ở sổ hai", [])
    assert len(store.list_messages(first)) == 2
    assert len(store.list_messages(second)) == 1
    assert store.list_messages(first)[1]["citations"][0].page == 2
    store.close()


def test_get_or_create_khong_nhan_doi(tmp_path):
    store = Store(tmp_path / "s.sqlite")
    assert store.get_or_create_notebook("Môn A") == store.get_or_create_notebook("Môn A")
    assert len(store.list_notebooks()) == 1
    store.close()


def test_chuan_hoa_nfc():
    composed = "Tài liệu"
    decomposed = "Ta\u0300i liê\u0323u"
    assert str(normalize_path(decomposed)) == str(normalize_path(composed))
