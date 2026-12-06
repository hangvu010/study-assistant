# 13 — Nhật ký sự cố (crash log)

Khi app thoát bất thường (nhất là bản Windows đóng gói exe, không có cửa sổ lệnh), file này là dấu vết duy nhất.

- Vị trí: `<thư mục dữ liệu>/logs/crash.log`, mặc định `data/logs/crash.log` (đổi bằng `SA_DATA_DIR`). Quá 1 MB thì chuyển thành `crash.log.1`.
- Bật trong `app.main()` trước khi tạo cửa sổ (`crashlog.install`).
- Ghi: (1) `faulthandler`: crash cấp C như segfault hay abort từ llama.cpp, Vulkan, Qt, kèm stack Python của mọi luồng; (2) lỗi Python không ai bắt, ở luồng chính và luồng nền; (3) cảnh báo và lỗi nghiêm trọng của Qt, mỗi thông báo ghi một lần.
- Thoát bình thường thì dòng cuối là `Kết thúc bình thường`. Thấy file kết thúc mà thiếu dòng đó thì lần chạy ấy đã chết đột ngột.
- Gặp lỗi: gửi file `crash.log` kèm bước vừa làm.

## Vụ thoát im lặng của `scripts/ui_smoke.py` (06/12/2026)

Hiện tượng: một lần chạy dừng ngay sau bước "khởi động model", không có `[OK]` nào nữa. Chỉ tìm ra khi đã dùng `grep` che mất phần còn lại, nên traceback không thấy.

Điều đã kiểm chứng:
- Khi một bước của script ném lỗi lúc hai QThread của cửa sổ còn chạy, Qt in `QThread: Destroyed while thread is still running` rồi abort (mã thoát 134). Script cũ không đóng cửa sổ khi lỗi. Đã sửa: `main()` bọc `try/finally` và luôn `window.close()`.
- Script gọi `window.ask_worker.warmup` thẳng từ luồng chính, nên llama.cpp nạp và chạy trên luồng chính rồi các câu hỏi sau chạy ở luồng khác. App thật dùng signal nên chạy ở luồng hỏi. Đã sửa cho giống app thật.
- Script bật `faulthandler` và `crashlog`, không còn nuốt lỗi.

Điều chưa kiểm chứng: nguyên nhân gốc của lần dừng đó. Bản script cũ chạy lại 5 lần liên tiếp đều qua (5/5, mã thoát 0), nên chưa tái hiện được. Xem số lần chạy của bản mới trong CHANGELOG.
