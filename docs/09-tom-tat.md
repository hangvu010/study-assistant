# 09 — Tóm tắt sau khi nạp

Khi một tài liệu nạp xong và không bị hủy, luồng hỏi gọi `summarize_document`.

Nếu bảng `document_briefs` đã có dòng của `document_id`, dùng lại, không gọi model. Nếu chưa có, vài đoạn đầu được đưa vào prompt. Model phải trả JSON `summary` và đúng ba `questions`. JSON bọc trong chữ thừa vẫn được cắt. Sai định dạng thì thử lại một lần. Đúng thì ghi SQLite.

Ba câu hiện thành nút. Bấm nút là hỏi câu đó.

Việc này chạy trên `AskWorker`, cùng luồng với câu hỏi, và nằm trong `ModelManager.hold()` để không nạp thêm một LLM.
