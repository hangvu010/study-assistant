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
- C1. Thiết kế lại giao diện: token, icon Lucide, QSS sáng/tối, thanh bên, 5 tab, panel nguồn ẩn được, thanh trạng thái, trạng thái trống/đang tải/lỗi, xoá tài liệu/notebook. Commit `66b2fa3`.

- C1b. Sửa quiz/thẻ thiếu mục: sinh từng đoạn, GBNF, rải đều, khử trùng. Đo trên vi_sample.pdf (CPU): quiz 4/4 (87,8 s) và 10/10 (333,6 s); thẻ 4/4 (42,8 s) và 10/10 (183,6 s). Commit `2c61d20`.
- C1c. Nhật ký sự cố `data/logs/crash.log`; sửa `ui_smoke.py` đóng cửa sổ khi lỗi và khởi động model đúng luồng. Smoke mới 5/5. Commit `ea84bd3`.
- C1d. Cỡ chữ pt, font Segoe UI, HiDPI PassThrough, chụp 125%/150%; sửa màu phụ theme tối. Commit `4e6212d`.

## Đang làm

- C2. Chế độ "Học cùng trợ lý", nhánh `wip/c2-teaching`.
  - Xong: `tutor/` (bảng SQLite + migration, SM-2, GBNF, máy trạng thái Đo → Kế hoạch → Dạy → Luyện), slot trong `AskWorker`, tab giao diện `ui/tutor_pane.py`, test model giả (unit + UI).
  - Còn: đo bằng model thật (`scripts/bench_tutor.py`), ảnh chụp, `docs/14-che-do-hoc-cung-tro-ly.md`, README, CHANGELOG, nguồn tham khảo, chạy cả bộ test rồi đẩy `main`.

## Bước tiếp

- C2. Chế độ "Học cùng trợ lý" (Probe → Plan có bản đồ cho người học duyệt → Teach từng bước có trích dẫn → Practice; JSON ràng buộc bằng GBNF; bảng khái niệm và mức nắm vững; nối quiz/thẻ và SRS). Ý tưởng: `study-assistant-notes/learnharness-teaching-ideas.md` (LearnHarness AGPL-3.0, chỉ học ý tưởng). Tab đã có sẵn, đang hiện trạng thái trống.

## Lỗi đã biết

- Quiz và thẻ xin N mục lớn hơn số ý thật trong tài liệu thì có thể ít hơn N (app dừng sớm khi cạn ý, không bịa). Trên vi_sample.pdf (4 đoạn) lần đo này đủ cả N=4 và N=10.
- Lần `ui_smoke.py` dừng im lặng (06/12, trước khi sửa script) không tái hiện được: 5 lần bản cũ và 5 lần bản mới đều mã 0. Nguyên nhân gốc vẫn chưa rõ; lần sau xem `data/logs/crash.log`.
- Giao diện 125%/150% mới kiểm offscreen trên Linux. Font Segoe UI và tỉ lệ màn hình thật trên Windows 11 chưa xem.

- Chưa kiểm xuống dòng trên Windows. Qt trên Linux offscreen đã bật `wordWrap`.
