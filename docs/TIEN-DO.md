# Tiến độ

Cập nhật mỗi lần đẩy `main`. Hash điền sau khi commit, trước khi push.

## Đã xong

- A1. Xuống dòng mọi vùng chữ (lịch sử, trích dẫn, tài liệu, câu trả lời, ghi chú PDF). Thanh ngang tắt.

## Đang làm

- A2. Nhãn trích dẫn ngắn: tên file + `trang N` / `slide N` / mục hoặc đoạn. Mã chunk chỉ trong tooltip.

## Bước tiếp của A2

1. Hàm thuần `citation_caption(source)` trong `ui/labels.py`.
2. PDF: `tên.pdf · trang N`. PPTX: `tên · slide N`. DOCX: `tên · heading hoặc đoạn N`.
3. Tooltip chứa `chunk_id`.
4. Sửa test UI đang kỳ vọng `[1] Bài giảng – trang 3`.
5. `pytest tests/unit/test_labels.py tests/ui/test_main_window.py` rồi commit riêng.

## Chưa làm

- A3 một khung chat, Markdown, không hiện câu trả lời hai lần.
- B1 stream token, thời gian, hủy.
- B2 tóm tắt và 3 câu gợi ý, cache SQLite.
- B3 tô đoạn trong QPdfView.
- B4 quiz và flashcard.
- B5 giao diện sáng/tối.

## Lỗi đã biết

- Chưa kiểm xuống dòng trên Windows. Qt trên Linux offscreen đã bật `wordWrap`.
