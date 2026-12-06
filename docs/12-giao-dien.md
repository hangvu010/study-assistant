# 12 — Giao diện

Ảnh chụp thật nằm ở `docs/screenshots/` (sinh bằng `python scripts/ui_smoke.py`, xem README mục Test).

## Bố cục

```
┌ Thanh bên ──────┬ Tab: Hỏi đáp · Tóm tắt · Quiz · Flashcard · Học cùng trợ lý ┬ Nguồn ─────────┐
│ Notebook [+][x] │                                              [sáng/tối][panel]│ Danh sách      │
│ Thêm tài liệu   │  nội dung tab                                                 │ trích dẫn      │
│ Tài liệu        │                                                               ├────────────────┤
│  tên · 12 trang │                                                               │ PDF, tô vàng   │
│  · đã lập chỉ mục│                                                              │ đoạn được trích│
│ Xoá tài liệu    │                                                               │                │
├─────────────────┴───────────────────────────────────────────────────────────────┴────────────────┤
│ việc đang làm                              Model: …  ·  Thiết bị: …  ·  Câu trả lời cuối: …        │
└────────────────────────────────────────────────────────────────────────────────────────────────────┘
```

- **Thanh bên:** chọn, tạo, xoá notebook; thêm tài liệu (PDF, DOCX, PPTX); mỗi tài liệu ghi số trang và trạng thái (`đang nạp`, `đã lập chỉ mục`, `lỗi khi nạp`). Lúc nạp có thanh tiến độ. Xoá tài liệu dọn cả SQLite, FTS5 và vector FAISS (`ingest/service.py: delete_document`), có hỏi lại trước khi xoá. File gốc trên máy không bị đụng.
- **Tab Hỏi đáp:** khung chat, ba câu gợi ý, ô hỏi, nút Hỏi và Hủy. Chữ hiện dần khi model sinh.
- **Tab Tóm tắt:** tóm tắt của tài liệu đang chọn và ba câu hỏi; bấm câu nào thì chuyển sang Hỏi đáp và hỏi luôn.
- **Tab Quiz, Flashcard:** nút Tạo ở góc phải tiêu đề. Logic chấm điểm và lật thẻ vẫn ở `StudyPane`; hai trang của nó được đặt vào hai tab.
- **Tab Học cùng trợ lý:** chưa làm. Tab hiện đúng một trạng thái trống nói rõ là đang xây dựng.
- **Panel Nguồn:** ẩn/hiện bằng nút ở góc tab. Bấm một trích dẫn khi panel đang ẩn thì panel tự mở.
- **Thanh trạng thái:** việc đang làm, tên model, thiết bị (lấy từ kế hoạch GPU sau khi khởi động model), thời gian câu trả lời cuối (token đầu, tổng).

## Trạng thái của từng màn hình

`ui/states.py: StatePanel` bọc nội dung mỗi tab, có 4 trạng thái: trống (kèm việc nên làm tiếp), đang tải (thanh chạy và câu nói đang làm gì), lỗi (nói lỗi gì, có nút Thử lại), có nội dung. Lỗi hiện tại chỗ, không bật hộp thoại chặn màn hình. Hộp thoại chỉ còn dùng để hỏi lại trước khi xoá.

## Token thiết kế

`ui/tokens.py` giữ hai bảng màu (sáng: giấy ấm `#f7f4ef`, chữ mực `#1c1917`, nhấn xanh rêu `#2f5d50`; tối: nền `#1c1917`, nhấn `#8fbfa9`), thang chữ (11, 12, 13, 15, 18 px) và khoảng cách (4, 8, 12, 16, 24 px, bo góc 4 px). `ui/qss.py: build_qss` ghép token thành QSS. Không có mã màu viết cứng ở chỗ khác, kể cả khung chat (`ChatView.set_palette`). Màu vàng chỉ dùng cho đoạn được tô trong PDF.

Hướng thiết kế: yên, nhiều chữ, giống trang sách. Không gradient, không bóng đổ, không emoji, không thẻ số liệu trang trí. Lý do chọn QSS thuần thay cho thư viện widget: `docs/adr/0003-giao-dien-qss-thuan.md`.

## Windows: font và tỉ lệ màn hình (125%, 150%)

- Font: `FONT_FAMILY` thử lần lượt `Segoe UI` (có sẵn trên Windows 11), `Noto Sans`, `Roboto`, `Helvetica Neue`, `Arial`, `DejaVu Sans`, rồi font không chân của hệ thống.
- Cỡ chữ dùng **pt** (8,5 / 9 / 10 / 11,5 / 14), không dùng px: pt đi theo tỉ lệ màn hình cùng icon và khung. Khoảng cách và bo góc vẫn là px logic của Qt, Qt tự nhân theo tỉ lệ.
- `app.configure_high_dpi()` đặt chính sách làm tròn `PassThrough` trước khi tạo `QApplication`. Mặc định Qt làm tròn 125% xuống 100% và 150% lên 200%.
- Kiểm bằng `scripts/ui_scale_shots.py` (không cần model) với `QT_SCALE_FACTOR=1.25` hoặc `1.5` chạy offscreen. Test `tests/ui/test_scale.py` chạy hai tỉ lệ đó và kiểm: tỉ lệ thật không bị làm tròn, ảnh đúng kích thước vật lý, không nút nào bị cắt chữ. Ảnh: `docs/screenshots/scale-*.png`.
- Chưa kiểm trên máy Windows thật: offscreen trên Linux chỉ mô phỏng tỉ lệ, font Segoe UI không có trong ảnh chụp.

## Icon

18 file SVG của Lucide (ISC) ở `ui/icons/`. `ui/icons.py: icon(tên, màu)` thay `currentColor` bằng màu token rồi vẽ ra `QIcon`, nên đổi sáng/tối là icon đổi màu theo.

## Sáng và tối

Nút mặt trăng/mặt trời ở góc tab gọi `apply_theme`. `QSettings` của ứng dụng `study-assistant` nhớ khóa `theme`. Chưa có khóa thì nền sáng.
