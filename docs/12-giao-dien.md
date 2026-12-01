# 12 — Sáng và tối

Nút "Sáng/Tối" gọi `apply_theme`. Hai bảng màu là chuỗi QSS: nền, chữ, ô nhập, nút. Không đổi luồng hỏi, nạp, hay cơ sở dữ liệu.

`QSettings` của ứng dụng `study-assistant` nhớ khóa `theme`. Lần mở sau dùng lại. Chưa có khóa thì nền sáng.
