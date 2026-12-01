# Tiến độ

Cập nhật mỗi lần đẩy `main`. Hash điền sau khi commit, trước khi push.

## Đã xong

- A1. Xuống dòng mọi vùng chữ. Commit `4e407bf`.
- A2. Nhãn trích dẫn ngắn. Commit ghi ở lần đẩy này.

## Đang làm

- A3. Một khung chat (bong bóng, Markdown). Bỏ ô câu trả lời riêng để không hiện hai lần.

## Bước tiếp của A3

1. `ChatView` một `QTextBrowser`: bong bóng user/assistant, `setMarkdown` hoặc HTML từ Markdown.
2. Bỏ `answer_view` riêng. Test UI đọc chữ từ khung chat.
3. Trích dẫn và PDF nằm cạnh hoặc dưới khung chat.
4. `pytest tests/ui/test_main_window.py` rồi commit riêng.

## Chưa làm
- B1 stream token, thời gian, hủy.
- B2 tóm tắt và 3 câu gợi ý, cache SQLite.
- B3 tô đoạn trong QPdfView.
- B4 quiz và flashcard.
- B5 giao diện sáng/tối.

## Lỗi đã biết

- Chưa kiểm xuống dòng trên Windows. Qt trên Linux offscreen đã bật `wordWrap`.
