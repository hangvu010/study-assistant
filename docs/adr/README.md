# Ghi quyết định kỹ thuật (ADR)

Mỗi lần thay đổi công nghệ lõi (ví dụ đổi PyMuPDF sang pypdfium2, chọn bản Vulkan thay CUDA), tạo một file `NNNN-ten-quyet-dinh.md` gồm: bối cảnh, các lựa chọn, quyết định, lý do, hệ quả, số đo làm căn cứ.

## Danh sách

| Số | Quyết định | Ngày |
|---|---|---|
| [0001](0001-python-3-12.md) | Python 3.12 thay cho 3.11.9 | 25/11/2026 |
| [0002](0002-du-lieu-train-tren-cloud.md) | Được train trên Kaggle/Colab bằng giáo trình trong lúc phát triển (đóng R09) | 25/11/2026 |
| [0003](0003-giao-dien-qss-thuan.md) | Giao diện QSS thuần sinh từ token, icon Lucide, không dùng PySide6-Fluent-Widgets (GPL) | 06/12/2026 |
| [0004](0004-chuyen-mac-dinh-qwen3-4b.md) | Chuyển LLM mặc định sang `Qwen3-4B-Q4_K_M` (giữ `1.7B` qua `--lite` và `SA_LLM_PATH`) | 19/12/2026 |
