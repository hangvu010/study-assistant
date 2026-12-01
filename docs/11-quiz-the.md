# 11 — Quiz và flashcard

Nút "Tạo quiz" và "Tạo thẻ" lấy vài đoạn đầu của tài liệu đang chọn. Model trả JSON.

Quiz: mỗi câu bốn lựa chọn, một đáp án đúng (chỉ số 0–3), lời giải thích, và `citation`. Flashcard: mặt trước, mặt sau, `citation`. `citation` phải là cụm ít nhất 8 ký tự có nguyên văn trong một chunk. Câu hoặc thẻ không đạt thì bị bỏ, không được bịa nguồn. JSON hỏng hoặc không còn mục nào thì thử lại một lần.

Bộ hợp lệ ghi vào `study_sets`. Chọn lại tài liệu thì quiz đã lưu hiện ra, kèm điểm khi bấm đáp án. Thẻ bấm "Lật thẻ" để xem mặt sau.

Việc sinh chữ chạy trên `AskWorker`, trong `ModelManager.hold()`.
