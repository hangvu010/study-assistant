# Tiến độ

Cập nhật mỗi lần đẩy `main`. Hash điền sau khi commit, trước khi push.

## Đã xong

- A1. Xuống dòng mọi vùng chữ. Commit `4e407bf`.
- A2. Nhãn trích dẫn ngắn. Commit `418701e`.
- A3. Một khung chat Markdown. Commit `a49c292`.
- B1. Token hiện dần, hủy, thời gian dưới câu. Commit ghi ở lần đẩy này.

## Đang làm

- B2. Sau khi nạp tài liệu: tóm tắt và 3 câu gợi ý, chạy ở worker, cache SQLite theo document, bấm để hỏi.

## Bước tiếp của B2

1. Bảng `document_briefs(document_id, summary, questions_json)`.
2. Hàm `build_brief(chunks, complete)` trả JSON, thử lại một lần nếu JSON hỏng.
3. `AskWorker.summarize(document_id)` gọi sau `ingest_done` nếu chưa có cache.
4. Ba nút câu hỏi gọi `_ask`.
5. Test với LLM giả, không gọi model thật.

## Chưa làm
- B3 tô đoạn trong QPdfView.
- B4 quiz và flashcard.
- B5 giao diện sáng/tối.

## Lỗi đã biết

- Chưa kiểm xuống dòng trên Windows. Qt trên Linux offscreen đã bật `wordWrap`.
