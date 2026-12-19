# Trợ lý học tập cá nhân (Study Assistant)

Ứng dụng desktop kiểu NotebookLM chạy **offline** trên Windows 11, ưu tiên tiếng Việt. Bạn tạo notebook cho từng môn, thả tài liệu bài giảng vào (PDF, DOCX, PPTX), rồi hỏi đáp. Câu trả lời có trích dẫn tới đúng trang hoặc slide và bấm vào để mở được.

Đồ án môn *Phát triển phần mềm ứng dụng trên nền tảng desktop*. Hạn nộp dự kiến: 15/12/2026.

> **Trạng thái (01/12/2026): bản GPU khuyến nghị là Vulkan, không phải CUDA.** Đã đo trên Windows 11 của Vũ Hà (i5-11400H, GTX 1650 Max-Q, 8 GB RAM): Vulkan trung vị khoảng 2 giây/câu, CPU khoảng 15 giây. App tự chọn GPU rời (không phải Intel UHD) và khởi động model ngầm lúc mở cửa sổ.

![Giao diện MVP chạy trên máy box](docs/img/mvp-ui-box.png)

## Cài đặt trên Windows 11 (Python 3.12)

Mở **PowerShell** trong thư mục dự án rồi chạy lần lượt:

```powershell
# 1. Tạo môi trường ảo (venv) bằng Python 3.12 và kích hoạt nó
python -m venv .venv          # "python --version" phải ra 3.12.x
.venv\Scripts\Activate.ps1
# (Nếu PowerShell chặn script: Set-ExecutionPolicy -Scope CurrentUser RemoteSigned)

# 2. Cài thư viện lõi + thư viện test
python -m pip install --upgrade pip
pip install -r requirements/base.txt -r requirements/dev.txt

# 3. Cài llama-cpp-python bản Vulkan (khuyến nghị trên máy có GTX 1650)
pip install -r requirements/gpu-vulkan.txt
#    Nếu vulkan-1.dll lỗi hoặc máy không có GPU, gỡ rồi cài bản CPU:
#    pip uninstall -y llama-cpp-python ; pip install -r requirements/cpu.txt

# 4. Cài chính dự án ở chế độ "editable" để import được study_assistant
pip install -e .

# 5. Tải model (cần internet MỘT lần, ~3,0 GB gồm Qwen3-4B + e5-small), rồi kiểm tra môi trường
#    (máy yếu thuần CPU có thể thêm cờ --lite để tải Qwen3-1.7B ~1,1 GB)
python scripts/download_models.py
python scripts/check_env.py
python scripts/bench_llm.py
```

Cần có **Microsoft Visual C++ Redistributable 2015–2022 x64** (llama-cpp-python và faiss cần).

## Chạy

```powershell
# Giao diện
python -m study_assistant

# Dòng lệnh (tiện để thử nhanh)
python -m study_assistant.cli add --notebook "Cấu trúc dữ liệu" tests\fixtures\vi_sample.pdf
python -m study_assistant.cli ask --notebook "Cấu trúc dữ liệu" "Ngăn xếp hoạt động theo nguyên tắc nào?"
python -m study_assistant.cli list
```

Dữ liệu (SQLite, FAISS) nằm ở `data/`, model ở `models/`. Đổi chỗ bằng biến môi trường `SA_DATA_DIR`, `SA_MODELS_DIR`. Chạy offline hoàn toàn sau bước tải model (đặt thêm `$env:HF_HUB_OFFLINE=1` để chắc chắn không gọi mạng).

Máy có cả Intel UHD và GTX 1650. App đặt `GGML_VK_VISIBLE_DEVICES` thành chỉ số GPU rời (`uma: 0`) trước khi nạp model. Muốn ép một card: `$env:SA_VK_DEVICE="1"`. Muốn chạy CPU dù đã cài Vulkan: `$env:SA_VK_DEVICE="cpu"`. `python scripts/check_env.py` in card sẽ được dùng. Lúc mở cửa sổ, model sinh một token ngầm để câu hỏi đầu không chờ khởi động shader.

## Test

```powershell
pytest -m "not model and not ui"     # unit test, không cần model, vài giây
pytest -m ui                         # giao diện (pytest-qt), dùng pipeline giả
pytest -m model -s                   # cần model: tìm kiếm thật + cổng MVP (vài phút trên CPU)
pytest                               # tất cả
```

Chụp lại ảnh giao diện (cần model, chạy thật từ nạp PDF tới quiz, khoảng 2 phút trên CPU):

```powershell
python scripts/ui_smoke.py           # ảnh vào docs/screenshots/, số đo vào smoke-report.json
```

Chạy thử một buổi "Học cùng trợ lý" với model thật (khoảng 8 phút trên CPU):

```powershell
python scripts/bench_tutor.py              # ghi eval/results/tutor_<tên máy>.json
$env:QT_QPA_PLATFORM="offscreen"; python scripts/tutor_shots.py   # ảnh docs/screenshots/tutor-*.png
$env:QT_QPA_PLATFORM="offscreen"; python scripts/tutor_c3_ui_shots.py  # ảnh phần mới C3, model giả
$env:QT_QPA_PLATFORM="offscreen"; python scripts/tutor_c3_shots.py     # cùng kịch bản, model thật (máy rảnh)
```

Đo số quiz, thẻ thật sinh được và thời gian (cần model; vài phút tới hơn chục phút trên CPU):

```powershell
python scripts/bench_study.py --n 4 10     # ghi eval/results/study_<tên máy>.json
```

Chụp giao diện ở tỉ lệ màn hình Windows (không cần model, mỗi lần vài giây):

```powershell
$env:QT_QPA_PLATFORM="offscreen"; $env:QT_SCALE_FACTOR="1.25"
python scripts/ui_scale_shots.py --tag 125     # đổi 1.25 thành 1.5 và --tag 150 cho 150%
```

App ghi nhật ký sự cố ở `data/logs/crash.log` (xem [docs/13-nhat-ky-su-co.md](docs/13-nhat-ky-su-co.md)).

Cổng MVP ghi kết quả từng câu (trang trích dẫn, thời gian, RAM) vào `eval/results/mvp_<tên máy>.json` khi đặt `SA_WRITE_RESULTS=1` (máy rảnh); chạy `pytest` thường chỉ ghi vào thư mục tạm, để không thay số đo đã công bố bằng số đo lúc máy bận.

## Đọc code theo thứ tự nào

| Thứ tự | Module | Học được gì |
|---|---|---|
| 1 | `ingest/loaders/pdf.py` + `ingest/normalize.py` | Đọc PDF theo trang, NFC tiếng Việt |
| 2 | `ingest/chunker.py` | Chia đoạn 300/50 theo câu và tiêu đề. `page_start` là trang của phần mới, không phải trang của phần gối |
| 3 | `storage/migrations/0001_init.sql` + `storage/db.py` + `index/fts.py` + `nlp/vi_tokenize.py` | SQLite, FTS5 BM25, tách từ |
| 4 | `index/embedder.py` + `index/faiss_store.py` + `retrieval/fusion.py` | Vector, cosine, RRF |
| 5 | `llm/prompts.py` + `llm/engine.py` + `llm/citations.py` + `retrieval/pipeline.py` | Prompt, Qwen3, trích dẫn, từ chối |
| 6 | `ui/workers.py` + `ui/main_window.py` + `ui/pdf_pane.py` | Hai QThread, nút Hủy, bấm trích dẫn mở `QPdfView` |
| 7 | `tutor/srs.py` + `tutor/store.py` + `tutor/prompts.py` + `tutor/machine.py` + `ui/tutor_pane.py` | SM-2, bảng ý/mức nắm vững, GBNF, máy trạng thái dạy học |

## Công nghệ

- Giao diện: PySide6 (Qt 6); việc nặng chạy trong QThread.
- Đọc tài liệu: PyMuPDF, python-docx, python-pptx.
- Tìm kiếm lai: BM25 (SQLite FTS5 + tách từ underthesea + khớp cụm nhãn–số) kết hợp tìm theo ngữ nghĩa (multilingual-e5-small + FAISS), hợp nhất bằng Weighted RRF.
- LLM cục bộ: Qwen3-4B GGUF Q4_K_M (~2,5 GB, mặc định — xem ADR 0004) chạy bằng llama.cpp (llama-cpp-python), tắt chế độ thinking (có thể đổi về Qwen3-1.7B qua biến môi trường `SA_LLM_PATH` hoặc `scripts/download_models.py --lite`).
- Fine-tune embedding cho tiếng Việt (sau MVP), train trên Kaggle (chính) hoặc Colab.
- Đóng gói: PyInstaller (onedir), model để ngoài exe.

## Máy mục tiêu

i5-11400H, GTX 1650 Max-Q 4 GB VRAM, RAM 8 GB, Windows 11, Python 3.12.4 (đã có sẵn trên máy, xem `docs/adr/0001-python-3-12.md`).

## Tài liệu thiết kế

| Tài liệu | Nội dung |
|---|---|
| [docs/01-phan-tich-yeu-cau.md](docs/01-phan-tich-yeu-cau.md) | Yêu cầu chức năng, phi chức năng, phụ thuộc và phiên bản |
| [docs/02-kien-truc.md](docs/02-kien-truc.md) | Kiến trúc, luồng dữ liệu, sơ đồ module, lược đồ SQLite, interface |
| [docs/03-cau-truc-repo.md](docs/03-cau-truc-repo.md) | Cấu trúc thư mục và cách tổ chức test |
| [docs/04-danh-sach-task.md](docs/04-danh-sach-task.md) | Task theo thứ tự phụ thuộc, theo tuần |
| [docs/05-rui-ro.md](docs/05-rui-ro.md) | Rủi ro tương thích (Windows, 8 GB RAM, 4 GB VRAM) và cách giảm |
| [docs/06-chien-luoc-train.md](docs/06-chien-luoc-train.md) | Chiến lược fine-tune embedding, Colab/Kaggle |
| [docs/07-tieu-chi-nghiem-thu.md](docs/07-tieu-chi-nghiem-thu.md) | Tiêu chí nghiệm thu từng mốc |
| [docs/nguon-tham-khao.md](docs/nguon-tham-khao.md) | Model, dataset, thư viện, dự án tham khảo kèm license |
| [docs/adr/](docs/adr/) | Các quyết định kỹ thuật đã đổi so với thiết kế ban đầu, kèm lý do |
| [docs/09-tom-tat.md](docs/09-tom-tat.md) | Tóm tắt và ba câu gợi ý sau khi nạp |
| [docs/10-to-trang.md](docs/10-to-trang.md) | Tô đoạn trích trên bản sao PDF |
| [docs/11-quiz-the.md](docs/11-quiz-the.md) | Quiz chấm điểm và thẻ lật, chỉ giữ mục bám chunk |
| [docs/12-giao-dien.md](docs/12-giao-dien.md) | Bố cục, token thiết kế, icon, trạng thái trống/đang tải/lỗi, sáng/tối |
| [docs/13-nhat-ky-su-co.md](docs/13-nhat-ky-su-co.md) | Nhật ký sự cố `crash.log`, vụ thoát im lặng của smoke test |
| [docs/14-hoc-cung-tro-ly.md](docs/14-hoc-cung-tro-ly.md) | Chế độ Học cùng trợ lý: Đo → Kế hoạch → Dạy → Luyện, GBNF, mức nắm vững, SM-2 |
| [docs/15-dong-goi.md](docs/15-dong-goi.md) | Đóng gói ứng dụng Windows bằng PyInstaller (onedir), tách model ngoài exe |
| [docs/screenshots/](docs/screenshots/) | Ảnh chụp các luồng chính, sinh bằng `scripts/ui_smoke.py` |

## Mốc

| Mốc | Hạn | Nội dung |
|---|---|---|
| M0 | 25/11 | Môi trường, khung app, đọc PDF theo trang |
| M1 | 2/12 | **MVP**: PDF → embedding → tìm kiếm lai → Qwen3-1.7B trả lời có số trang |
| M2 | 6/12 | Benchmark 200 câu |
| M3 | 9/12 | Đánh giá, fine-tune embedding, so sánh 1.7B và 4B |
| M4 | 12/12 | Quiz, flashcard (P2) |
| M5 | 15/12 | Đóng gói exe, báo cáo, demo |

## Nguyên tắc

- App hoàn chỉnh chạy offline: tài liệu của người dùng cuối không rời khỏi máy. Trong lúc phát triển được dùng giáo trình để train trên Kaggle/Colab (`docs/adr/0002-du-lieu-train-tren-cloud.md`).
- Mỗi module có test trước khi tích hợp; chưa có test thì chưa tính là xong.
- Không đổi công nghệ lõi mà không ghi lý do (xem `docs/adr/`).
- Không bịa số liệu: mọi bảng sinh từ `eval/results/`.

## License

AGPL-3.0 (tương thích với PyMuPDF, xem `docs/05-rui-ro.md`, R08).
