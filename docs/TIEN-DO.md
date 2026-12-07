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

- C2. Chế độ "Học cùng trợ lý": Đo → Kế hoạch → Dạy → Luyện, GBNF, bảng ý/mức nắm vững, SM-2 nối `study_sets`, tab giao diện, test model giả (unit + UI), đo model thật (`scripts/bench_tutor.py`, `scripts/tutor_shots.py`). Bộ test đầy đủ: 151 passed (497,9 s); ruff sạch. Chi tiết `docs/14-hoc-cung-tro-ly.md`. Commit: xem `git log` nhánh `main` (HASH_C2).

## Đang làm

- Không có.

## Bước tiếp

- C3. Ô "nghĩ thành lời" ở pha Dạy để lời giảng lại bám chỗ hiểu lầm; nút Hủy riêng cho tab trợ lý; gắn `concept_id` cho câu quiz/thẻ để bài luyện từ quiz/thẻ cũng đổi mức nắm vững; khôi phục đúng câu đang làm khi mở lại app; đo chế độ này trên Windows/Vulkan.

## Lỗi đã biết

- Chế độ Học cùng trợ lý: mỗi bước có model mất 40 đến 90 s trên CPU box (mở đầu 140 đến 230 s); đóng app giữa buổi thì lần sau bắt đầu lại từ pha Đo; model 1.7B đôi khi rút số ý khác nhau giữa hai lần chạy và gán tiền đề sai (đã lọc); chưa đo trên Windows/Vulkan. Danh sách đầy đủ ở docs/14.
- Quiz và thẻ xin N mục lớn hơn số ý thật trong tài liệu thì có thể ít hơn N (app dừng sớm khi cạn ý, không bịa). Trên vi_sample.pdf (4 đoạn) lần đo này đủ cả N=4 và N=10.
- Lần `ui_smoke.py` dừng im lặng (06/12, trước khi sửa script) không tái hiện được: 5 lần bản cũ và 5 lần bản mới đều mã 0. Nguyên nhân gốc vẫn chưa rõ; lần sau xem `data/logs/crash.log`.
- Giao diện 125%/150% mới kiểm offscreen trên Linux. Font Segoe UI và tỉ lệ màn hình thật trên Windows 11 chưa xem.

- Chưa kiểm xuống dòng trên Windows. Qt trên Linux offscreen đã bật `wordWrap`.
