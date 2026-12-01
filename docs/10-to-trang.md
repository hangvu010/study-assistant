# 10 — Tô đoạn khi bấm trích dẫn

`PdfPane.open_at` nhận thêm đoạn chữ. `highlight_copy` mở file bằng PyMuPDF, tìm tối đa 12 từ đầu của đoạn trên đúng trang (`search_for`), rồi `add_highlight_annot`. Kết quả ghi ra thư mục tạm. File gốc không có annotation mới.

Không tìm thấy chữ thì `QPdfView` vẫn nhảy tới trang đó của file gốc.

Lịch sử chat lưu thêm `quote` (240 ký tự đầu của chunk) để lần mở sau vẫn tô được.
