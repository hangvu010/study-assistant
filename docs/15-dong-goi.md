# Đóng gói ứng dụng Windows (`PyInstaller onedir`)

## 1. Nguyên tắc
- Đóng gói chế độ **onedir** (`dist/StudyAssistant/StudyAssistant.exe`) để app khởi động nhanh và không phải giải nén hàng trăm MB thư viện mỗi lần mở.
- **Không nhét `models/` và `data/` vào trong file `.exe`** (model Qwen3-4B + embedding `multilingual-e5-small` nặng khoảng 3,0 GB; máy yếu thuần CPU có thể dùng `--lite` với Qwen3-1.7B).
- Khi chạy bản đã đóng gói (`sys.frozen == True`), hàm `config.app_root()` tự trỏ về thư mục chứa `StudyAssistant.exe` nên app đọc `models/` và tạo `data/` ngay cạnh file `.exe` (hoặc theo biến môi trường `SA_MODELS_DIR` / `SA_DATA_DIR`).

## 2. Cách đóng gói trên Windows 11
Mở PowerShell tại thư mục gốc repo:

```powershell
.venv\Scripts\Activate.ps1
pip install pyinstaller
python scripts/build_exe.py
```

File cấu hình nằm ở `packaging/study_assistant.spec` (tự gom `0001_init.sql`, bộ icon SVG `ui/icons/` và các thư viện động của `llama_cpp`, `faiss`, `underthesea`, `pymupdf`).

## 3. Bố cục thư mục phát hành

```text
StudyAssistant/
├── StudyAssistant.exe
├── _internal/            # Python runtime, PySide6, llama_cpp, faiss...
├── models/               # Chép từ thư mục models/ của repo (để ngoài exe)
│   ├── llm/Qwen3-4B-Q4_K_M.gguf   # (hoặc Qwen3-1.7B-Q4_K_M.gguf nếu dùng bản --lite)
│   └── embedding/multilingual-e5-small/
└── data/                 # Tự sinh khi chạy (app.db, faiss/, logs/crash.log)
```

## 4. Checklist kiểm tra trên máy sạch
1. Mở `StudyAssistant.exe`, kiểm tra thanh trạng thái nhận đúng thiết bị (`GPU Vulkan` hoặc `CPU`).
2. Tạo notebook, thêm 1 file PDF, chờ nạp xong và tạo Tóm tắt.
3. Hỏi 1 câu, bấm trích dẫn `[1]` trong khung chat và trong panel Nguồn để xác nhận mở đúng trang PDF có tô vàng.
4. Thử Quiz, Flashcard và Học cùng trợ lý với nút chọn ngôn ngữ `Tiếng Việt` / `Ngôn ngữ gốc tài liệu`.
5. Đóng app, kiểm tra `data/logs/crash.log` kết thúc bình thường (mã 0).
