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

- C0. Kiểm tra lại A1 đến B5 trên máy Linux CPU: 85 passed (gồm test model), ruff sạch. Thêm `scripts/ui_smoke.py` và ảnh trong `docs/screenshots/`. Commit `ddbba9d`.

- C0b. Sửa tô vàng không hiện trong QPdfView (bake) và quiz chép khuôn mẫu prompt. Commit `c33af5a`.
- C1. Thiết kế lại giao diện: token, icon Lucide, QSS sáng/tối, thanh bên, 5 tab, panel nguồn ẩn được, thanh trạng thái, trạng thái trống/đang tải/lỗi, xoá tài liệu/notebook. Commit: xem `git log` ("Thiết kế lại giao diện").

## Đang làm

- Không có.

## Bước tiếp

- C2. Chế độ "Học cùng trợ lý" (Probe → Plan có bản đồ cho người học duyệt → Teach từng bước có trích dẫn → Practice; JSON ràng buộc bằng GBNF; bảng khái niệm và mức nắm vững; nối quiz/thẻ và SRS). Ý tưởng: `study-assistant-notes/learnharness-teaching-ideas.md` (LearnHarness AGPL-3.0, chỉ học ý tưởng). Tab đã có sẵn, đang hiện trạng thái trống.

## Lỗi đã biết

- Quiz: xin 4 câu nhưng model 1.7B thường chỉ cho ít hơn số câu bám đúng tài liệu (smoke 06/12: 1 câu trước khi sửa prompt, 3 câu sau khi sửa).
- `scripts/ui_smoke.py`: 1 trong 4 lần chạy trên máy Grok Bot dừng im lặng ngay sau bước khởi động model (không in lỗi). Chưa tái hiện được, chưa rõ nguyên nhân.
- Giao diện mới mới chụp trên Linux offscreen, chưa xem trên Windows (font Segoe UI, tỉ lệ màn hình).

- Chưa kiểm xuống dòng trên Windows. Qt trên Linux offscreen đã bật `wordWrap`.
