# 03 — Dữ liệu

## Block

Loader không trả chuỗi trần. Mỗi khối có `text`, `page` (hoặc `None`) và `label`.

- PDF: một trang không rỗng, `page` từ 1, nhãn `trang 3`. PyMuPDF đọc text của đúng trang đó.
- DOCX: mỗi đoạn không rỗng. Word không có số trang ổn định nếu không render, nên `page` là `None`. Nhãn dạng `Chương 1 · đoạn 4`. Heading đang hiệu lực được nhớ khi gặp style bắt đầu bằng `Heading`.
- PPTX: một slide có chữ, `page` là số slide từ 1, nhãn `slide 2`.

`load_document` chọn loader theo đuôi file. Pipeline không rẽ nhánh sau bước này.

## Chunk

Token đếm bằng tiếng tách theo khoảng trắng, không phải token BPE. BPE cần tokenizer của model nặng ngay lúc nạp file.

Cửa sổ 450, gối 60. Phần gối nằm trong `text` để câu bị cắt còn ngữ cảnh. `page_start` và `label` lấy ở tiếng đầu tiên *sau* phần gối (với đoạn đầu file thì lấy tiếng đầu). `page_end` là trang của tiếng cuối. Xem `docs/adr/0003-page-start.md`.

`text_seg` là `text` sau underthesea, cụm nhiều tiếng nối bằng `_`.

## SQLite

Một file cho mọi sổ.

- `notebooks`, `documents`, `chunks`
- `chunks_fts`: FTS5, `tokenize = "unicode61 remove_diacritics 0 tokenchars '_'"`
- `vectors`: float32 của từng đoạn
- `messages`: role, nội dung, JSON trích dẫn, thời điểm

`remove_diacritics 0` vì nghĩa tiếng Việt đổi khi mất dấu (`ma`, `má`, `mà`). `tokenchars '_'` để `mật_mã` là một token. Trigger đồng bộ FTS khi thêm hoặc xóa đoạn.

Nạp lại cùng path trong một sổ thì xóa đoạn cũ trước. Sửa file rồi nạp lại không được giữ chỉ mục cũ.

Lịch sử lọc theo `notebook_id`. Sổ khác không thấy câu của sổ này.
