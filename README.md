# Trợ lý học tập offline

Ứng dụng desktop cho một sinh viên đọc giáo trình trên máy riêng, không gọi API trả phí. Hỏi đáp bám tài liệu đã nạp và mở đúng trang khi bấm trích dẫn.

Máy mục tiêu: Windows 11, 8 GB RAM, GTX 1650 4 GB. Mã giữ một model nặng trong RAM và đường dẫn Unicode (tên file tiếng Việt).

File zip MVP đính kèm không có trên đĩa lúc dựng repo (`/agent/uploads` trống). Phần lõi được viết lại theo đúng stack đã chốt, không phải bản sao từng byte của zip. Đọc `CHANGELOG.md` trước khi mang đi bảo vệ.

## Chạy

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python check_env.py
python -m study_assistant ui
```

Trên Linux/macOS thì kích hoạt venv bằng `source .venv/bin/activate`.

Nạp và hỏi từ dòng lệnh:

```bash
python -m study_assistant ingest --notebook "Mật mã" "Tài liệu/chương 1.pdf"
python -m study_assistant ask --notebook "Mật mã" "RSA là gì?"
```

SQLite mặc định nằm ở `data/study.sqlite`. Đổi bằng `--db` hoặc biến `STUDY_DB`.

## Model local

Không tải model trong lúc cài đặt thường, vì torch và GGUF dễ làm đầy máy 8 GB.

```bash
pip install -r requirements-models.txt
```

Đặt file `models/Qwen3-1.7B-Q4_K_M.gguf` hoặc trỏ `STUDY_LLM_PATH`. Thinking của Qwen3 tắt qua `enable_thinking=False`. `STUDY_N_GPU_LAYERS` mặc định `0` (chạy CPU) để card 4 GB còn chỗ vẽ màn hình.

Chưa có model thì tìm kiếm BM25 vẫn chạy. Câu trả lời khi đó là các đoạn tìm được, không phải câu do LLM viết.

Đo tốc độ khi đã có file GGUF:

```bash
python scripts/bench_llm.py
```

JSON ghi vào `eval/results/`. Khóa `machine` là máy vừa chạy. Thiếu model thì mọi số đo để `null`.

## Kiểm tra

```bash
pytest
ruff check study_assistant tests scripts check_env.py
```

## Đọc mã theo thứ tự bảo vệ

1. `study_assistant/chunker.py` — vì sao `page_start` không được lùi về trang trước.
2. `study_assistant/loaders/` — PDF, DOCX, PPTX cùng một kiểu `Block`.
3. `study_assistant/store.py` và `segment.py` — FTS5, dấu tiếng Việt, lịch sử chat.
4. `study_assistant/rrf.py` — gộp hạng BM25 và vector.
5. `study_assistant/refusal.py` — hai lớp từ chối.
6. `study_assistant/model_manager.py` — một model nặng.
7. `study_assistant/ui/workers.py` và `ui/pdf_pane.py` — hỏi trong lúc nạp, bấm trích dẫn mở trang.

Tài liệu dài hơn nằm trong `docs/`.
