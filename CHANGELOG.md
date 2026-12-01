# Nhật ký

## 0.2.0

Các mục P0 trên nền stack 0.1.0.

- Bấm trích dẫn PDF mở đúng trang trong `QPdfView` (trang giao diện đếm từ 0, trích dẫn đếm từ 1).
- Lịch sử chat ghi trong SQLite theo từng sổ và hiện lại khi chọn sổ.
- Thêm loader DOCX (heading + số đoạn) và PPTX (số slide), đi qua `load_document`.
- Hai luồng riêng cho nạp và hỏi, cộng một nút Hủy. Model nặng vẫn chỉ một cái nhờ `ModelManager`.
- `page_start` lấy trang của tiếng mới sau phần gối, không lấy trang của token đầu đoạn.
- `scripts/bench_llm.py` ghi tok/s, thời gian tới token đầu, RAM, VRAM. Thiếu model thì số đo là null.
- `check_env.py` in driver GPU và VRAM trống khi có `nvidia-smi`.

## 0.1.0

Nền MVP theo đặc tả đã chốt: Python 3.12, PySide6, PyMuPDF, cắt 450/60, SQLite FTS5 với underthesea, tokenizer `unicode61 remove_diacritics 0 tokenchars '_'`, multilingual-e5-small trên CPU, FAISS, RRF, Qwen3-1.7B Q4_K_M qua llama-cpp-python, trích dẫn từ metadata, hai lớp từ chối, ModelManager, CLI.

Bản zip gốc không có trên máy lúc nhập repo, nên 0.1.0 trong cây này là mã viết lại theo đặc tả đó, không phải commit unzip nguyên tệp.
