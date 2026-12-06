# Tiến độ

Cập nhật mỗi lần đẩy `main`. Hash điền sau khi commit, trước khi push.

## Đã xong

- A1. Xuống dòng mọi vùng chữ. Commit `4e407bf`.
- A2. Nhãn trích dẫn ngắn. Commit `418701e`.
- A3. Một khung chat Markdown. Commit `a49c292`.
- B1. Token hiện dần, hủy, thời gian dưới câu. Commit `640db13`.
- B2. Tóm tắt và ba câu gợi ý, cache SQLite. Commit `3776ed0`.
- B3. Tô đoạn trích trên bản sao PDF, file gốc không đổi. Commit `02ae3e4`.
- B4. Quiz và flashcard, bỏ mục không bám chunk, lưu SQLite. Commit `971c948`.
- B5. Nút sáng/tối, nhớ trong QSettings. Commit `e7087fe`.

- C0. Kiểm tra lại A1 đến B5 trên máy Linux CPU: 85 passed (gồm test model), ruff sạch. Thêm `scripts/ui_smoke.py` và ảnh trong `docs/screenshots/`. Commit: xem `git log`.

## Đang làm

- C1. Thiết kế lại giao diện (token màu/chữ/khoảng cách, icon SVG, QSS sáng/tối, thanh bên, tab, panel PDF thu gọn được, thanh trạng thái).

## Bước tiếp

- Sau C1: chế độ "Học cùng trợ lý" (C2).

## Lỗi đã biết

- Quiz: model 1.7B thường chỉ cho 1 đến 2 câu bám đúng chữ trong tài liệu khi xin 4 câu (lần chạy smoke 06/12: 1 câu).

- Chưa kiểm xuống dòng trên Windows. Qt trên Linux offscreen đã bật `wordWrap`.
