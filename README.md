# Study Assistant

Ứng dụng desktop kiểu NotebookLM chạy **100% offline** trên Windows 11, ưu tiên tiếng Việt. Tạo notebook theo từng chủ đề, nạp tài liệu (`.pdf`, `.docx`, `.pptx`), hỏi đáp có trích dẫn nhảy thẳng tới đúng trang/slide kèm tô vàng, tự tạo tóm tắt, quiz, flashcard **SM-2** và chế độ gia sư 4 pha — toàn bộ dữ liệu không bao giờ rời khỏi máy.

`Windows 11` · `Python 3.12` · `PySide6` · `Hybrid RAG` · `Qwen3-4B / llama.cpp Vulkan` · `AGPL-3.0`

![Giao diện Study Assistant](docs/img/mvp-ui-box.png)

## Tính năng chính

- **Đọc tài liệu đa định dạng:** Hỗ trợ `.pdf`, `.docx` và `.pptx` (gồm bảng và speaker notes), chuẩn hóa Unicode NFC tiếng Việt, tự làm sạch tiêu đề PDF lặp, tách nhãn cấu trúc dính liền số (ví dụ `Ví dụ1` → `Ví dụ 1`) và cảnh báo các trang ảnh/sơ đồ ít chữ.
- **Hỏi–đáp bám nguồn kiểu NotebookLM:**
  - **Hybrid RAG:** Kết hợp tìm kiếm từ khóa `SQLite FTS5 BM25` (tách từ `underthesea` + khớp chính xác cụm nhãn–số như `Ví dụ 1`, `Mục 6.4`) và tìm kiếm ngữ nghĩa `multilingual-e5-small` + `FAISS`, hợp nhất bằng **Weighted RRF**.
  - **Chống bịa 2 lớp:** Cổng bằng chứng kép (cosine + BM25) trước khi gọi LLM, kết hợp prompt siết nguồn và kiểm chứng trích dẫn ở đầu ra — số trang luôn lấy từ metadata SQLite, không lấy từ chữ LLM sinh.
  - **Lọc phạm vi & ngữ cảnh nối tiếp:** Checkbox chọn nguồn tài liệu ngay trong notebook, nhớ 2 lượt hỏi–đáp gần nhất cho câu hỏi nối tiếp, và gom tiêu đề mục cho câu hỏi tổng quan/mục lục.
- **Trích dẫn tương tác:** Bấm `[k]` trong khung chat, trong panel Nguồn, hoặc nút **Xem nguồn** ở Quiz/Flashcard/Gia sư để mở đúng trang/slide PDF có tô vàng. PDF tô vàng đọc từ `QBuffer` trong RAM nên không sửa file gốc và không để rác file tạm.
- **Công cụ học tập tích hợp:**
  - **Tóm tắt & gợi ý:** Sinh tóm tắt + 3 câu hỏi gợi ý bằng GBNF, lưu cache riêng theo ngôn ngữ (`Tiếng Việt` / `Ngôn ngữ gốc tài liệu`).
  - **Quiz & Flashcard:** Rải đều toàn tài liệu, kiểm chứng bám chunk, gắn nguồn bấm xem được và chấm ôn tập lặp lại ngắt quãng **SM-2** (`Quên / Khó / Nhớ`).
  - **Học cùng trợ lý (Tutor):** Quy trình 4 pha `Đo → Kế hoạch → Dạy → Luyện`, theo dõi mức nắm vững theo từng khái niệm và đồng bộ lịch ôn SM-2.
- **Tối ưu cho laptop phổ thông:** Chạy tác vụ nặng trên `QThread` (có nút Hủy và stream token), tự phát hiện và ưu tiên GPU rời Vulkan (tránh iGPU, fallback CPU an toàn), khởi động model ngầm khi mở cửa sổ, giao diện Sáng/Tối hỗ trợ HiDPI `125%`/`150%`, và nhật ký sự cố `data/logs/crash.log`.

## Kết quả đánh giá (Benchmarks)

Đo trên Windows 11 (`i5-11400H`, `GTX 1650 Max-Q 4 GB VRAM`, `8 GB RAM`), bộ **200 câu hỏi** trên 6 tài liệu thực tế (PDF, DOCX, PPTX; 238 chunk; `vi-vi` và `vi-en`). Chi tiết từng nhóm và bảng quét ngưỡng nằm tại [eval/results/exp_000/tables.md](eval/results/exp_000/tables.md).

### Truy hồi lai (`hybrid_app`, 170 câu có đáp án)

| Cấu hình | Recall@5 (95% CI) | Hit@5 (95% CI) | MRR@10 (95% CI) | nDCG@5 (95% CI) | p50 / p95 (ms) |
|---|---|---|---|---|---|
| `bm25_raw` | 0.835 [0.783, 0.885] | 0.888 [0.841, 0.935] | 0.723 [0.667, 0.779] | 0.731 [0.675, 0.783] | 3.2 / 5.72 |
| `dense` | 0.788 [0.730, 0.843] | 0.853 [0.800, 0.906] | 0.742 [0.691, 0.795] | 0.726 [0.674, 0.778] | 42.69 / 118.39 |
| `hybrid_app` | **0.868** [0.821, 0.910] | **0.923** [0.882, 0.959] | **0.771** [0.718, 0.821] | **0.768** [0.718, 0.813] | 186.65 / 311.28 |

### Sinh câu trả lời (`Qwen3-4B-Q4_K_M`, toàn bộ 200 câu, `MIN_DENSE_SCORE = 0.75`)

| Chỉ số | Kết quả |
|---|---|
| Trích đúng trang (`answerable`) | **151/170** (`88.8%`) |
| Trích đúng chunk gold (`answerable`) | **148/170** (`87.1%`) |
| Từ chối đúng (`unanswerable`) | **29/30** (`96.7%` — in-domain `14/15`, out-domain `15/15`) |
| Từ chối oan (`wrongly_refused`) | **10/170** (`5.9%`) |
| Nguồn dự phòng (`fallback_citations`) / Marker bịa | `0` / `1` (đã lọc) |
| Trung vị TTFT / tổng thời gian | `3.85 s` / `6.99 s` |
| Peak RSS | `2,966 MB` |

### Hiệu năng LLM cục bộ (`scripts/bench_llm.py`)

- **Model mặc định:** `Qwen3-4B-Q4_K_M.gguf` (Vulkan, `GTX 1650 Max-Q`)
- **Tốc độ:** `30.5 tok/s` · **TTFT:** `0.46 s` · **Peak RSS:** `2,495 MB`

## Yêu cầu hệ thống

- **Hệ điều hành:** Windows 11 (x64)
- **RAM:** 8 GB trở lên
- **GPU (khuyến nghị):** GPU hỗ trợ Vulkan ≥ 4 GB VRAM (có fallback chạy CPU)
- **Môi trường dev:** Python 3.12 và **Microsoft Visual C++ Redistributable 2015–2022 x64**

## Cài đặt (Quick Start)

Mở **PowerShell** tại thư mục gốc repository:

```powershell
# 1. Tạo và kích hoạt virtualenv Python 3.12
python -m venv .venv
.venv\Scripts\Activate.ps1

# 2. Cài thư viện lõi + dev
python -m pip install --upgrade pip
pip install -r requirements/base.txt -r requirements/dev.txt

# 3. Cài llama-cpp-python bản Vulkan (máy không có GPU thì dùng requirements/cpu.txt)
pip install -r requirements/gpu-vulkan.txt

# 4. Cài package ở chế độ editable
pip install -e .

# 5. Tải model (cần mạng một lần: ~3,0 GB gồm Qwen3-4B + multilingual-e5-small)
#    Máy yếu thuần CPU có thể thêm --lite để tải Qwen3-1.7B (~1,1 GB)
python scripts/download_models.py
python scripts/check_env.py
python scripts/bench_llm.py
```

## Sử dụng

```powershell
# Giao diện desktop
python -m study_assistant

# Dòng lệnh (CLI)
python -m study_assistant.cli add --notebook "Tai lieu" tests\fixtures\vi_sample.pdf
python -m study_assistant.cli ask --notebook "Tai lieu" "Ngăn xếp hoạt động theo nguyên tắc nào?"
python -m study_assistant.cli list
```

### Biến môi trường hỗ trợ

| Biến | Ý nghĩa | Mặc định |
|---|---|---|
| `SA_LLM_PATH` | Đường dẫn tới file model `.gguf` khác (ví dụ `Qwen3-1.7B-Q4_K_M.gguf`) | `models/llm/Qwen3-4B-Q4_K_M.gguf` |
| `SA_MODELS_DIR` | Thư mục chứa `llm/` và `embedding/` | `<app_root>/models` |
| `SA_DATA_DIR` | Thư mục lưu `app.db`, `faiss/`, `logs/` | `<app_root>/data` |
| `SA_VK_DEVICE` | Ép thiết bị Vulkan theo chỉ số (`0`, `1`) hoặc `cpu` | Tự chọn GPU rời (`uma: 0`) |
| `SA_MIN_DENSE_SCORE` | Ngưỡng cosine của cổng bằng chứng Lớp 1 | `0.75` |
| `HF_HUB_OFFLINE` | Đặt `1` để khóa tuyệt đối truy cập mạng của Hugging Face | Không đặt |

## Đóng gói bản chạy độc lập Windows (`.exe`)

Đóng gói chế độ **PyInstaller `onedir`** (model để ngoài file `.exe` để khởi động nhanh):

```powershell
pip install pyinstaller
python scripts/build_exe.py
```

Kết quả xuất tại `dist/StudyAssistant/StudyAssistant.exe` (~1.06 GB riêng phần app; ~3.82 GB khi chép kèm `models/` gồm `Qwen3-4B` và `multilingual-e5-small`). Xem hướng dẫn chi tiết và checklist kiểm tra tại [docs/15-dong-goi.md](docs/15-dong-goi.md).

## Kiến trúc & Cấu trúc dự án

| Module | Vai trò |
|---|---|
| `src/study_assistant/ingest/` | Đọc PDF/DOCX/PPTX, làm sạch tiêu đề, chuẩn hóa NFC, chia đoạn `300/50` |
| `src/study_assistant/storage/` | SQLite + migration (`notebooks`, `documents`, `chunks`, `messages`, `document_briefs`, `study_sets`, `srs_items`) |
| `src/study_assistant/nlp/` | Tách từ tiếng Việt (`underthesea`) và đếm token |
| `src/study_assistant/index/` | FTS5 BM25 (+ `phrase_search`), embedding `multilingual-e5-small`, FAISS |
| `src/study_assistant/retrieval/` | Hợp nhất Weighted RRF, gom ngữ cảnh, cổng từ chối 2 lớp, điều phối `RAGPipeline` |
| `src/study_assistant/llm/` | Engine `llama.cpp` Vulkan, chọn GPU, prompt tiếng Việt, kiểm chứng trích dẫn |
| `src/study_assistant/study/` | Tóm tắt + câu hỏi gợi ý, sinh Quiz & Flashcard có GBNF và kiểm chứng bám nguồn |
| `src/study_assistant/tutor/` | Máy trạng thái gia sư 4 pha, theo dõi khái niệm và thuật toán SM-2 |
| `src/study_assistant/ui/` | Giao diện PySide6, `QThread` worker, `PdfPane` đọc qua `QBuffer`, icon Lucide, theme Sáng/Tối |
| `eval/` | Bộ script đo truy hồi, sinh câu trả lời và tính metric có 95% CI |

Tài liệu thiết kế chi tiết: [docs/02-kien-truc.md](docs/02-kien-truc.md), [docs/14-hoc-cung-tro-ly.md](docs/14-hoc-cung-tro-ly.md), [docs/15-dong-goi.md](docs/15-dong-goi.md), và các quyết định kỹ thuật trong [docs/adr/](docs/adr/).

## Kiểm thử & Benchmark

```powershell
# Lint
ruff check src tests scripts eval

# Unit test & UI test (230 passed, không cần model)
pytest -m "not model" -q

# Test tích hợp với model thật (5 passed)
pytest -m model -s

# Chạy đánh giá truy hồi, sinh câu trả lời và sinh lại bảng Markdown
python eval/run_retrieval.py
python eval/run_generation.py --limit 0 --out eval/results/exp_000/generation_qwen4b_full200.json
python scripts/make_tables.py
```

Các công cụ kiểm tra giao diện & đo hiệu năng: `scripts/ui_smoke.py`, `scripts/ui_scale_shots.py`, `scripts/bench_study.py`, `scripts/bench_tutor.py`.

## Giới hạn hiện tại & Hướng phát triển

- **OCR cho PDF scan / slide ảnh:** Tài liệu PDF hoàn toàn không có text layer bị từ chối nạp; slide lẫn ảnh ít chữ được cảnh báo số trang khi nạp và từ chối trung thực khi hỏi vào phần ảnh. Hướng phát triển: tích hợp worker OCR tùy chọn.
- **Truy vấn tổng hợp nhiều tài liệu (`multi_doc`):** Nhóm câu hỏi trải rộng trên nhiều file hiện đạt `Recall@5 = 0.500` do `TOP_K_FINAL = 5` dễ bị một tài liệu chiếm ưu thế. Hướng phát triển: phân bổ slot top-K cân bằng theo tài liệu khi chọn nhiều nguồn.
- **Tối ưu dung lượng bản đóng gói:** Chuyển embedding từ PyTorch/`sentence-transformers` sang **ONNX Runtime** để giảm mạnh dung lượng thư mục `_internal/`.

## License

Phát hành theo giấy phép **AGPL-3.0** (tương thích với PyMuPDF; xem [docs/05-rui-ro.md](docs/05-rui-ro.md), mục R08).
