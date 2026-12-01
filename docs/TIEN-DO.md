# Tiến độ

Cập nhật mỗi lần đẩy `main`. Hash điền sau khi commit, trước khi push.

## Đã xong

- A1. Xuống dòng mọi vùng chữ. Commit `4e407bf`.
- A2. Nhãn trích dẫn ngắn. Commit `418701e`.
- A3. Một khung chat Markdown. Commit `a49c292`.
- B1. Token hiện dần, hủy, thời gian dưới câu. Commit `640db13`.
- B2. Tóm tắt và ba câu gợi ý, cache SQLite. Commit `3776ed0`.
- B3. Tô đoạn trích trên bản sao PDF, file gốc không đổi. Commit ghi ở lần đẩy này.

## Đang làm

- B4. Quiz trắc nghiệm và flashcard từ các chunk của tài liệu đang chọn.

## Bước tiếp của B4

1. Bảng `study_sets(id, document_id, kind, payload_json, created_at)`. `kind` là `quiz` hoặc `cards`.
2. `study/quiz.py`: `parse_quiz` đòi N câu, mỗi câu 4 lựa chọn, `answer` 0–3, `explanation`, `citation`. `citation` phải là chuỗi con của một chunk (so khớp không phân biệt hoa thường). Câu không bám nguồn thì bỏ. JSON hỏng hoặc còn 0 câu thì thử lại một lần.
3. `study/cards.py`: mặt trước, mặt sau, `citation` cùng luật bám nguồn.
4. `AskWorker.make_quiz(document_id, n)` và `make_cards(document_id, n)` trong `hold()`, rồi `save` SQLite.
5. UI: nút "Tạo quiz" và "Tạo thẻ" theo tài liệu đang chọn. Quiz: chọn đáp án, hiện điểm và giải thích. Thẻ: bấm để lật.
6. Test LLM giả: JSON sai rồi đúng; câu có citation không nằm trong chunk bị loại.

## Chưa làm
- B5 giao diện sáng/tối.

## Lỗi đã biết

- Chưa kiểm xuống dòng trên Windows. Qt trên Linux offscreen đã bật `wordWrap`.
