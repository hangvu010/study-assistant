# ADR 0003: Giao diện dùng QSS thuần sinh từ token, không dùng thư viện widget ngoài

Ngày: 06/12/2026

## Bối cảnh

Giao diện MVP xếp mọi thứ trong hai cột, màu viết cứng trong từng file. Đồ án cần giao diện trông chuyên nghiệp khi bảo vệ, có sáng/tối, và vẫn phải giải thích được từng dòng code.

## Các lựa chọn

1. **PySide6-Fluent-Widgets.** Đẹp sẵn kiểu Windows 11, nhưng bản miễn phí theo giấy phép **GPL-3.0**: phân phối file exe thì toàn bộ app phải mở mã theo GPL. Thêm một phụ thuộc lớn, nhiều widget riêng phải học.
2. **qt-material hoặc theme có sẵn khác.** Ít code, nhưng trông giống mọi app Material khác và khó chỉnh cho đúng tông giấy/mực.
3. **QSS thuần sinh từ token (chọn).** Một file token (`ui/tokens.py`) giữ màu, cỡ chữ, khoảng cách. `ui/qss.py` ghép token thành stylesheet. Icon SVG của Lucide (ISC, cho phép dùng thương mại, chỉ cần giữ thông báo bản quyền) được tô màu lúc chạy.

## Quyết định

Chọn phương án 3. Không thêm thư viện Python nào: chỉ dùng QtWidgets, QtSvg có sẵn trong PySide6.

## Lý do

- Không vướng GPL. Giấy phép ISC của Lucide nằm ở `src/study_assistant/ui/icons/LICENSE-lucide.txt`.
- Một nơi đổi màu: sáng và tối dùng cùng một khuôn QSS, chỉ khác bảng màu, nên không lệch nhau.
- Dễ trình bày khi bảo vệ: token là dữ liệu, QSS là một hàm, test kiểm được cả hai.

## Hệ quả

- QSS không có bóng đổ hay hiệu ứng chuyển động. Chấp nhận: hướng thiết kế là phẳng, tĩnh, đọc nhiều chữ.
- Rich text trong khung chat chỉ hiểu một phần CSS, nên khung chat vẽ bằng bảng HTML một ô.
- Thêm icon mới phải tải đúng file SVG từ gói `lucide-static` (bản đang dùng 1.88.0) vào `ui/icons/`.
