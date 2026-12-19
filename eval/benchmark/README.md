# Benchmark 200 câu hỏi (M2)

Bộ câu hỏi đánh giá bám sát cơ cấu **40 / 40 / 40 / 30 / 20 / 30** trong `docs/07-tieu-chi-nghiem-thu.md`:

| Loại (`category`) | Số câu | Ý nghĩa |
|---|---|---|
| `definition` | 40 | Định nghĩa, khái niệm, viết tắt, thành phần |
| `explanation` | 40 | Giải thích nguyên lý, so sánh, vai trò, ưu/nhược điểm |
| `algorithm_formula` | 40 | Công thức, quy trình/bước thao tác, cú pháp, thuật toán |
| `multi_chunk` | 30 | Câu cần ghép ≥ 2 chunk khác nhau trong cùng một tài liệu |
| `multi_doc` | 20 | Câu cần ghép thông tin từ ≥ 2 tài liệu khác nhau |
| `unanswerable` | 30 | 15 câu gần chủ đề (`unanswerable_in_domain`) + 15 câu ngoài chủ đề (`unanswerable_out_domain`) |

## Quy tắc bản quyền & lưu trữ

- Tài liệu giáo trình thật và file câu hỏi chứa trích đoạn nguyên văn (`gold.quote`) **phải** đặt trong `eval/private/` (đã nằm trong `.gitignore`, **không bao giờ commit**).
- Mặc định script đọc tại `eval/private/benchmark_200.jsonl` và tài liệu tại `eval/private/`.
- Kết quả xuất vào `eval/results/exp_000/` **chỉ chứa chỉ số tổng hợp, ID câu, phân loại, độ trễ và thông tin máy**, không chứa trích đoạn tài liệu gốc.

## Lệnh kiểm tra và chạy đo

```powershell
# 1. Xác nhận 200/200 câu hợp lệ, 100% gold ánh xạ được tới chunk thật
.\.venv\Scripts\python.exe scripts/validate_benchmark.py

# 2. Đánh giá 4 cấu hình truy hồi + quét ngưỡng từ chối Lớp 1
.\.venv\Scripts\python.exe eval/run_retrieval.py

# 3. Kiểm chứng sinh câu trả lời trên Qwen3-4B (mẫu phân tầng 24 câu, hoặc --limit 0 cho cả 200)
.\.venv\Scripts\python.exe eval/run_generation.py --limit 24

# 4. Sinh bảng Markdown cho báo cáo từ JSON
.\.venv\Scripts\python.exe scripts/make_tables.py
```
