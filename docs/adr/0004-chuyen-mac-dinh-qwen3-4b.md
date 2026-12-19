# ADR 0004: Chuyển LLM mặc định từ `Qwen3-1.7B-Q4_K_M` sang `Qwen3-4B-Q4_K_M`

- Ngày: 19/12/2026. Trạng thái: đã chốt bởi Vũ Hà.

## Bối cảnh
Ở MVP ban đầu, ứng dụng dùng `Qwen3-1.7B-Q4_K_M.gguf` (`1.107,4 MB`) để tối ưu bộ nhớ và tốc độ trên CPU/GPU 4 GB VRAM. Khi kiểm thử thực tế với tài liệu tiếng Anh và câu hỏi tiếng Việt nhiều ràng buộc (`Tutorial 1 (UI).pdf`), bản `1.7B` dù nhận đúng chunk vẫn gặp hiện tượng bịa tên nút giao diện (`Apply to all projects`, `1 day = 16 hours` ở `CL7`) và trích lệch marker `[1]` thay vì `[2]`.

## Các lựa chọn
1. **Giữ `Qwen3-1.7B-Q4_K_M` làm mặc định:** Nhẹ nhất (`~1,1 GB`), trả lời nhanh hơn (~`4,9 s`/câu trên Vulkan), nhưng dễ trộn nguồn nhiễu hoặc bịa chi tiết giao diện trên truy vấn Việt–Anh khó.
2. **Chuyển mặc định sang `Qwen3-4B-Q4_K_M` (`~2,5 GB`, Apache-2.0) và giữ `1.7B` làm bản `--lite` tùy chọn:** Cải thiện đáng kể độ bám nguồn/lọc bịa ở câu cross-lingual và tổng hợp đa mục; vẫn chạy full GPU Vulkan trên GTX 1650 Max-Q 4 GB VRAM.
3. **Bật chế độ `<think>` dài trên `Qwen3-1.7B`:** Chậm hơn (~`14 s`/câu), vẫn không khắc phục dứt điểm giới hạn dung lượng mô hình.

## Quyết định
Chuyển LLM mặc định trong `src/study_assistant/config.py` và `scripts/download_models.py` sang **`Qwen3-4B-Q4_K_M.gguf`** (`unsloth/Qwen3-4B-GGUF`, Apache-2.0). Giữ tùy chọn **`--lite`** trong `scripts/download_models.py` và biến môi trường **`SA_LLM_PATH`** để người dùng máy thuần CPU vẫn chạy được bằng `Qwen3-1.7B-Q4_K_M.gguf`.

## Lý do & Số đo làm căn cứ
Đo thực tế trên `VuNguyenHa` (Windows 11, i5-11400H, GTX 1650 Max-Q 4 GB VRAM Vulkan, driver `610.62`, RAM 8 GB):
- **`scripts/bench_llm.py` (`eval/results/bench_VuNguyenHa.json`):** `ttft_s = 0,461 s`, `decode_tok_s = 30,543 tok/s`, `output_tokens = 229`, `total_s = 7,926 s`, `rss_loaded_mb = 2.147,8 MB`, `rss_after_close_mb = 80,0 MB`, `peak_rss_mb = 2.495,2 MB`.
- **`pytest -m model -s` với mặc định `Qwen3-4B`:** **5 passed, 222 deselected in 205,62 s** (`page_correct = 10/10`, `refused_correctly = 3/3`, `wrongly_refused = 0`, `peak_rss_mb = 2.438 MB`, `ingest_seconds_4_pages = 37,05 s`).
- **Đối chứng `CL1–CL8` trên `Tutorial 1 (UI).pdf` (`19/12/2026`):** Cả hai chạy full GPU Vulkan (`fell_back_to_cpu = False`). `4B` đạt `peak_rss_mb = 3.010 MB` (so với `2.429 MB` của `1.7B`, vẫn an toàn dưới trần `8 GB`), sửa triệt để lỗi bịa nút & lệch trích dẫn ở `CL7`, sạch hơn ở `CL6`/`CL3`/`CL4`.

## Hệ quả
- Dung lượng tải model lần đầu tăng từ ~`1,6 GB` lên ~`3,0 GB` (`Qwen3-4B-Q4_K_M` + `multilingual-e5-small`).
- Tốc độ sinh trên Vulkan GTX 1650 rất mượt (~`30,5 tok/s`); máy không có GPU rời nên dùng `--lite` + `SA_LLM_PATH` trỏ tới `Qwen3-1.7B-Q4_K_M.gguf`.
- Cần tiếp tục theo dõi lỗi dịch từ lẻ (vd `Friday` → `Thứ Năm` ở `CL5` trong lần benchmark `CL1–CL8`) trên bộ đánh giá 200 câu.
