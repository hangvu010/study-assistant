# Tiến độ

Cập nhật mỗi lần đẩy `main`. Hash điền sau khi commit, trước khi push.

## Đã xong

- A1. Xuống dòng mọi vùng chữ. Commit `4e407bf`.
- A2. Nhãn trích dẫn ngắn. Commit `418701e`.
- A3. Một khung chat Markdown. Commit `a49c292`.
- B1. Token hiện dần, hủy, thời gian dưới câu. Commit `640db13`.
- B2. Tóm tắt và ba câu gợi ý, cache SQLite. Commit `3776ed0`.
- B3. Tô đoạn trích trên bản sao PDF, file gốc không đổi. Commit `02ae3e4`.
- B4. Quiz và flashcard, bỏ mục không bám chunk, lưu SQLite. Commit ghi ở lần đẩy này.

## Đang làm

- B5. Nút chuyển giao diện sáng / tối. Không bắt buộc cho bài bảo vệ. Mặc định vẫn sáng.

## Bước tiếp của B5

1. `ui/theme.py` hai chuỗi QSS ngắn: nền, chữ, nút, ô nhập. Không đụng logic.
2. `MainWindow` nút "Sáng/Tối". `apply_theme(app, name)` và nhớ lựa chọn trong `QSettings` tổ chức `study-assistant`.
3. Test: sau `apply_theme(window, "dark")` thì `window.styleSheet()` có màu nền tối. Bấm nút đổi sang stylesheet còn lại.
4. `pytest tests/ui/test_theme.py`.

## Chưa làm
- Không còn mục trong danh sách A1–B5.

## Lỗi đã biết

- Chưa kiểm xuống dòng trên Windows. Qt trên Linux offscreen đã bật `wordWrap`.
