# Tiến độ

Cập nhật mỗi lần đẩy `main`. Hash điền sau khi commit, trước khi push.

## Đã xong

- A1. Xuống dòng mọi vùng chữ. Commit `4e407bf`.
- A2. Nhãn trích dẫn ngắn. Commit `418701e`.
- A3. Một khung chat Markdown. Commit `a49c292`.
- B1. Token hiện dần, hủy, thời gian dưới câu. Commit `640db13`.
- B2. Tóm tắt và ba câu gợi ý, cache SQLite. Commit ghi ở lần đẩy này.

## Đang làm

- B3. Bấm trích dẫn mở QPdfView đúng trang và tô đoạn được trích. Không khớp thì chỉ mở trang.

## Bước tiếp của B3

1. `highlight_pdf(src, dest, page, quote)` dùng PyMuPDF `search_for` rồi `add_highlight_annot` trên bản sao, không sửa file gốc.
2. `PdfPane.open_at` nhận quote. Có rect thì nạp bản sao. Không có thì nạp file gốc.
3. Test: PDF một trang có chữ "RSA", quote "RSA" thì file đích có annotation. Quote "không có" thì không có annotation.
4. `pytest tests/unit/test_highlight.py tests/ui/test_pdf_and_workers.py`.

## Chưa làm
- B4 quiz và flashcard.
- B5 giao diện sáng/tối.

## Lỗi đã biết

- Chưa kiểm xuống dòng trên Windows. Qt trên Linux offscreen đã bật `wordWrap`.
