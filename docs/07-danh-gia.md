# 07 — Đánh giá

## Test

`pytest` không tải e5 và không tải GGUF. Embedding trong test là `HashEmbedder`. LLM trong test là `ScriptedLLM`, để kiểm tra trích dẫn không bị câu chữ của model ghi đè.

Nhóm test:

- Cắt đoạn, gồm ca overlap kéo về trang trước.
- PDF, DOCX, PPTX và đường dẫn có dấu.
- FTS giữ dấu, nạp lại xóa đoạn cũ.
- RRF, hai lớp từ chối, lịch sử theo sổ.
- ModelManager không giữ hai model.
- Hỏi trong lúc nạp (loader của file thứ hai bị chặn, câu hỏi vẫn xong).
- Hủy trước khi ghi.
- `QPdfView` đứng ở trang 2 khi trích dẫn nói trang 2.
- `check_env` không điền driver khi `nvidia-smi` không chạy.
- `bench_llm` thiếu file thì `decode_tok_s` và `ttft_s` là null.

## Bench

`scripts/bench_llm.py` chỉ điền số khi hàm sinh token thật sự chạy.

- `ttft_s`: từ lúc gọi sinh tới token khác rỗng đầu tiên.
- `decode_tok_s`: các token sau token đầu chia cho thời gian sau token đầu. Một token thì để null.
- RAM: RSS tiến trình, MB.
- VRAM: `nvidia-smi` trước và sau. Không có lệnh thì null.

Khóa `machine` lấy từ `platform` của máy vừa chạy (`study_assistant/machine.py`). Không chép số từ máy Windows mục tiêu vào JSON của máy khác.

## Chưa kiểm trên Windows

Môi trường viết mã này là Linux, không có `nvidia-smi`. Chưa xác nhận trên Windows 11:

- Cài wheel `llama-cpp-python` và bản CUDA nếu bật `STUDY_N_GPU_LAYERS`.
- `QPdfView` với driver màn hình của GTX 1650.
- Đường dẫn kiểu `D:\Tài liệu\chương 1.pdf` trên filesystem NTFS (logic NFC đã có, chưa chạy trên NTFS).
- RAM thật khi Qt + e5 + Qwen cùng phiên. ModelManager giảm đỉnh, chưa đo trên đúng máy 8 GB.
- Bộ gõ tiếng Việt và font giao diện Qt trên Windows.

`python check_env.py` trên máy đó sẽ cho driver và VRAM thật. `python scripts/bench_llm.py` cho tok/s thật sau khi đặt file GGUF.
