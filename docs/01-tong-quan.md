# 01 — Tổng quan

Trợ lý này giúp một sinh viên hỏi bài trong giáo trình đã có trên máy. Nó không thay giáo viên và không được bịa số trang.

Việc người dùng làm được:

- Tạo sổ tay cho từng môn.
- Nạp PDF, DOCX, PPTX. Tên file tiếng Việt là đường dẫn Unicode bình thường.
- Hỏi bằng tiếng Việt. Câu trả lời kèm nhãn trích dẫn.
- Bấm trích dẫn PDF để xem đúng trang. DOCX và PPTX hiện heading/đoạn hoặc số slide cùng đoạn chữ.
- Hỏi tiếp trong lúc một file khác đang nạp, hoặc bấm Hủy.
- Đóng ứng dụng rồi mở lại vẫn thấy hội thoại của sổ đó.

Việc cố ý không làm:

- Không gọi API trả phí.
- Không cần Docker.
- Không giữ đồng thời model nhúng và model sinh trên máy 8 GB.
- Không lấy số trang từ câu chữ của model. Trang nằm trong metadata lúc cắt đoạn.
