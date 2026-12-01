# Nhật ký thay đổi

Định dạng theo [Keep a Changelog](https://keepachangelog.com/vi/1.1.0/). Mỗi mốc ghi: đã thêm/sửa gì, kết quả test thực tế, số đo thực tế, lỗi còn tồn tại.

## [Chưa phát hành]

### 25/11/2026: MVP (P0) chạy được trên máy box (Linux, CPU)

#### Đã thêm
- Mã nguồn `src/study_assistant/`: đọc PDF theo trang (PyMuPDF), NFC + bỏ header/footer lặp, chia đoạn theo câu/tiêu đề 450/60 token (đếm bằng tokenizer e5), SQLite có tách notebook, FTS5 BM25 với underthesea (`unicode61 remove_diacritics 0 tokenchars '_'`), e5-small CPU (`query:`/`passage:`) + FAISS, RRF (10 + 10 → 5), ngữ cảnh ≤ 2400 token Qwen, Qwen3-1.7B Q4_K_M qua llama-cpp-python với khối `<think>` rỗng, kiểm tra trích dẫn (trang lấy từ metadata), từ chối 2 lớp, `ModelManager` (1 model nặng), giao diện PySide6 tối giản + 1 QThread, CLI `add/ask/list`.
- `scripts/check_env.py`, `scripts/download_models.py`.
- `requirements/` (base, cpu, gpu-cuda, gpu-vulkan, dev) cho Python 3.12.
- Test: 31 unit, 2 UI (pytest-qt, pipeline giả), 5 integration cần model. PDF mẫu tự viết `tests/fixtures/vi_sample.pdf` (4 trang) và `vi_bio.pdf` (1 trang), sinh bằng `tests/fixtures/make_fixtures.py`; 13 câu hỏi trong `mini_benchmark.jsonl` (10 có đáp án, 3 ngoài tài liệu).
- ADR 0001 (Python 3.12), ADR 0002 (được train trên Kaggle/Colab lúc phát triển, đóng R09). Chế độ "Gia sư" giải đề ghi vào hướng mở rộng (F20, P3).
- Mục 10 "Hiện trạng code MVP" trong `docs/02-kien-truc.md`; nguồn ý tưởng trong `docs/nguon-tham-khao.md` mục 4.1.

#### Đã sửa
- Lỗi luồng: nối signal của worker với lambda khiến hàm chạy trên luồng nền và sửa widget từ sai luồng. Đã đổi sang phương thức của cửa sổ (`_on_progress`).
- Repo chính thức `Qwen/Qwen3-1.7B-GGUF` chỉ có bản Q8_0, nên tải Q4_K_M từ `unsloth/Qwen3-1.7B-GGUF`.

#### Kết quả test thực tế (box: Linux, Intel Xeon 8 vCPU, Python 3.12.16, llama-cpp-python 0.3.36 bản CPU)
- `pytest` (tất cả): **38 passed in 119.32s** (lần chạy cuối; lần trước 105.81s).
- Cổng MVP `tests/integration/test_mvp.py` trên PDF mẫu: **10/10** câu trích đúng trang gold, **3/3** câu ngoài tài liệu bị từ chối, 0 câu có đáp án bị từ chối nhầm, 0 trích dẫn bịa, 0 trích dẫn sang notebook khác. File chi tiết: `eval/results/mvp_grok-bot-vm-200320283.json`.
- Từ chối lớp 2 (tắt cổng cosine): LLM tự từ chối 3/3 câu ngoài tài liệu.
- Lưu ý: PDF mẫu nhỏ và dễ; kết quả này **chưa nói lên** chất lượng trên giáo trình thật.

#### Số đo (box CPU, KHÔNG phải máy Vũ Hà)
- Nạp PDF mẫu 4 trang (4 chunk), gồm cả nạp e5: 6,12 giây (lần chạy cuối; lần trước 5,66 giây).
- Hỏi đáp, 10 câu có đáp án (lần chạy cuối): thời gian tới token đầu 0,18–6,22 giây, **trung vị 4,99 giây**; câu trả lời đầy đủ 1,30–8,88 giây, **trung vị 7,10 giây**. Prompt 1.271–1.280 token, câu trả lời 20–67 token. Câu nhanh bất thường (0,18 giây) là do llama.cpp dùng lại bộ nhớ đệm prompt khi ngữ cảnh giống câu trước. Câu đầu tiên còn cộng thêm thời gian nạp LLM.
- Câu bị từ chối ở lớp 1: 27–48 ms (không gọi LLM).
- RAM cao nhất (e5 + torch + Qwen3-1.7B bản CPU, n_ctx 4096), đo bằng `ru_maxrss`: 3.645 MB khi chạy riêng một script; 3.837 MB trong lần chạy `pytest` đầy đủ (cùng tiến trình với các test khác). Riêng e5 + torch sau khi nạp: 1.312 MB. Trên GPU, trọng số LLM nằm ở VRAM nên RAM dự kiến thấp hơn [chưa đo].
- CLI chạy nguội (mở tiến trình, nạp e5 và LLM, trả lời 110 token): khoảng 24 giây.

#### Còn mở
- Chưa chạy trên Windows 11 của Vũ Hà: cài đặt, FTS5, faiss, underthesea, llama-cpp-python CPU/Vulkan/CUDA, đường dẫn có dấu, xung đột OpenMP giữa torch và faiss (R13).
- Chưa đo GPU (M1.7), chưa có `bench_llm.py`.
- Ngưỡng cosine 0,80 mới hiệu chỉnh trên PDF mẫu.
- Chưa có: bấm trích dẫn mở trang (T14), lịch sử chat, nút huỷ, DOCX/PPTX/TXT/MD, kéo thả.

### 19/11/2026
- Bộ tài liệu thiết kế bước 1 (`docs/01`–`07`, `nguon-tham-khao.md`), README.
- Kiểm chứng sơ bộ trên box (Python 3.11): Qwen3-1.7B Q4_K_M chạy bằng llama-cpp-python 0.3.36 (CPU, ctx 4096), KV cache 448 MiB, RSS 2,25 GB; e5-small + torch CPU RSS khoảng 851 MB; FTS5 mặc định bỏ dấu, nên phải dùng `remove_diacritics 0 tokenchars '_'`; underthesea 9.5.0 chạy offline.

## [M0] – dự kiến 25/11/2026
## [M1 – MVP] – dự kiến 2/12/2026
## [M2] – dự kiến 6/12/2026
## [M3] – dự kiến 9/12/2026
## [M4] – dự kiến 12/12/2026
## [M5 – Nộp bài] – dự kiến 15/12/2026
