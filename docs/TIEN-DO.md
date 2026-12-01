# Tiến độ

Cập nhật mỗi lần đẩy `main`. Hash điền sau khi commit, trước khi push.

## Đã xong

- A1. Xuống dòng mọi vùng chữ. Commit `4e407bf`.
- A2. Nhãn trích dẫn ngắn. Commit `418701e`.
- A3. Một khung chat Markdown. Commit ghi ở lần đẩy này.

## Đang làm

- B1. Token hiện dần trong khung chat. Hủy vẫn được. Hết câu thì gắn trích dẫn. Hiện thời gian tới token đầu và tổng thời gian.

## Bước tiếp của B1

1. Khi `answer_ready`, ghi `first_token_ms` và `total_ms` dưới bong bóng.
2. Nếu `cancelled`, bong bóng là "Đã hủy." và không ghi lịch sử (pipeline đã vậy).
3. Test giả pipeline có stats, kiểm tra chữ "token đầu" trong khung chat.
4. `pytest tests/ui/test_main_window.py tests/ui/test_chat_view.py`.

## Chưa làm
- B2 tóm tắt và 3 câu gợi ý, cache SQLite.
- B3 tô đoạn trong QPdfView.
- B4 quiz và flashcard.
- B5 giao diện sáng/tối.

## Lỗi đã biết

- Chưa kiểm xuống dòng trên Windows. Qt trên Linux offscreen đã bật `wordWrap`.
