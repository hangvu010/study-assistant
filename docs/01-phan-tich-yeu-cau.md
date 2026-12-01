# 01. Phân tích yêu cầu

> Trạng thái: bản thiết kế bước 1 (chưa có code ứng dụng). Ngày lập: 19/11/2026. Hạn nộp dự kiến: 15/12/2026.
> Quy ước: **[Đã kiểm chứng]** là thông tin mình đã tra hoặc chạy thử, có nguồn trong `nguon-tham-khao.md`. **[Ước tính]** là con số chưa đo trên máy của bạn.

## 1. Bối cảnh và mục tiêu

Ứng dụng desktop trợ lý học tập kiểu NotebookLM, chạy **hoàn toàn offline** trên Windows 11, ưu tiên tiếng Việt. Người học tạo "notebook" cho từng môn, thả tài liệu bài giảng vào, rồi hỏi đáp. Câu trả lời phải có trích dẫn về đúng trang (PDF), slide (PPTX) hoặc tiêu đề/đoạn (DOCX).

Máy mục tiêu: i5-11400H (6 nhân, 12 luồng), GTX 1650 Max-Q 4 GB VRAM, RAM 8 GB.

Ràng buộc cứng:
- Không dùng API trả phí, không bắt buộc Docker.
- Không chạy đồng thời nhiều model nặng (LLM, embedding lớn, reranker lớn).
- Không đưa tài liệu cá nhân hoặc tài liệu có bản quyền lên cloud.
- Mọi số liệu trong báo cáo phải đo thật; không bịa.

## 2. Yêu cầu chức năng

Mức ưu tiên: P0 bắt buộc, P1 cần cho điểm cao, P2 làm nếu kịp (tháng này chỉ quiz và flashcard), P3 hướng mở rộng.

| Mã | Chức năng | Ưu tiên | Ghi chú |
|---|---|---|---|
| F01 | Tạo, đổi tên, xoá notebook; mỗi notebook tách biệt hoàn toàn dữ liệu | P0 | Mọi truy vấn lọc theo `notebook_id` |
| F02 | Thêm tài liệu bằng kéo thả hoặc hộp chọn file: PDF, DOCX, PPTX, TXT, MD | P0 | PDF phải xong trước (cổng MVP) |
| F03 | Trích xuất văn bản kèm vị trí: số trang (PDF), số slide (PPTX), đường dẫn tiêu đề và chỉ số đoạn (DOCX), dòng/tiêu đề (MD) | P0 | Không suy đoán số trang |
| F04 | Chia chunk theo cấu trúc, khoảng 450 token, chồng lấn khoảng 60 | P0 | Đếm token bằng tokenizer của model embedding |
| F05 | Lập chỉ mục BM25 (SQLite FTS5, tách từ underthesea) và vector (FAISS CPU) | P0 | Chạy nền, có thanh tiến độ, huỷ được |
| F06 | Tìm kiếm lai: top 10 BM25 + top 10 vector, hợp nhất RRF, chọn 5 chunk | P0 | Reranker là tuỳ chọn (P1) |
| F07 | Hỏi đáp bằng Qwen3-1.7B (GGUF Q4_K_M, llama.cpp), trả lời dạng stream | P0 | Tắt thinking mode |
| F08 | Trích dẫn bấm được, mở đúng trang/slide của nguồn | P0 | Kiểm tra hợp lệ trước khi hiển thị |
| F09 | Từ chối trả lời khi không có bằng chứng | P0 | Hai lớp: ngưỡng truy hồi và lời từ chối của LLM |
| F10 | Lưu lịch sử chat theo notebook | P0 | SQLite |
| F11 | Xem, xoá, lập chỉ mục lại tài liệu; trạng thái xử lý từng file | P0 | |
| F12 | Cài đặt: đường dẫn model, số layer đưa lên GPU, bật/tắt reranker, nhiệt độ | P0 | |
| F13 | Chọn model embedding (gốc / đã fine-tune), tự lập chỉ mục lại khi đổi | P1 | Không trộn vector khác chiều |
| F14 | Bộ công cụ đánh giá: chạy benchmark 200 câu, xuất bảng kết quả | P1 | Chạy bằng script, không nằm trong UI chính |
| F15 | Sinh quiz trắc nghiệm từ notebook, có trích dẫn nguồn của từng câu | P2 | |
| F16 | Flashcard sinh từ tài liệu, ôn tập | P2 | SM-2 nếu kịp |
| F17 | Tóm tắt tài liệu | P2 | Chỉ làm nếu còn thời gian |
| F18 | Fine-tune Qwen, tìm chéo notebook, bản đồ kiến thức | P3 | Ghi vào hướng mở rộng |
| F19 | OCR cho PDF scan (Tesseract) | Bỏ | Ghi vào hướng mở rộng |
| F20 | **Chế độ "Gia sư" giải đề** (thêm 25/11): tải đề lên, app tìm kiến thức liên quan trong giáo trình rồi model hướng dẫn từng bước, được phép dùng hiểu biết ngoài tài liệu nhưng phải ghi rõ đoạn nào "ngoài tài liệu" | P3 | Hướng mở rộng, **không thuộc MVP**; chỉ làm sau khi phần lõi xong (Vũ Hà chốt 25/11) |

## 3. Yêu cầu phi chức năng

| Mã | Yêu cầu | Cách đo |
|---|---|---|
| N01 | Chạy offline sau khi tải model; không có lệnh gọi mạng lúc chạy | Rút mạng và chạy kịch bản MVP; đặt `HF_HUB_OFFLINE=1` |
| N02 | Giao diện không đơ: việc nặng chạy trong worker | Đồng hồ "nhịp tim" 100 ms trên luồng UI; ghi lại độ trễ lớn nhất khi ingest và khi sinh câu trả lời |
| N03 | Trong một thời điểm chỉ có một model nặng được nạp | `ModelManager` ghi log nạp/giải phóng; test đơn vị kiểm tra ràng buộc |
| N04 | Peak RAM của app không vượt ngân sách (xem `05-rui-ro.md`, mục RAM) | psutil ghi peak RSS |
| N05 | Peak VRAM ≤ 3,5 GB khi chạy Qwen3-1.7B | nvidia-ml-py (NVML) |
| N06 | Dữ liệu người dùng nằm trong `%LOCALAPPDATA%\StudyAssistant` (hoặc thư mục người dùng chọn) | Kiểm tra thủ công |
| N07 | Mỗi module có test; chưa có test thì chưa tính là xong | `pytest` xanh; danh sách test trong `04-danh-sach-task.md` |
| N08 | Tái lập được: cố định phiên bản thư viện, seed, cấu hình thí nghiệm `exp_00x` | File `requirements/*.txt`, `training/configs/exp_00x.yaml` |
| N09 | Đóng gói `.exe` (PyInstaller, chế độ thư mục), model để ngoài exe | Chạy trên máy Windows chưa cài Python |
| N10 | Văn bản tiếng Việt chuẩn hoá Unicode NFC ở mọi khâu | Test đơn vị với chuỗi NFD |
| N11 | Tài liệu cập nhật: README, CHANGELOG, tài liệu kiến trúc | Kiểm tra ở mỗi mốc |

## 4. Phụ thuộc kỹ thuật (Python 3.12, Windows 11 x64)

> **CẬP NHẬT 25/11/2026 (ADR 0001):** chuyển sang **Python 3.12** vì máy Vũ Hà có sẵn 3.12.4. Đã tra lại wheel Windows cho 3.12 của mọi gói (kết quả trong ADR 0001). Thay đổi phiên bản: **numpy 2.4.6 → 2.5.5**, transformers 5.23.0 → 5.24.1; các gói khác giữ nguyên. Phiên bản chốt nằm ở `requirements/*.txt`. Phần chữ bên dưới về 3.11 giữ lại làm lịch sử.

Các phiên bản dưới đây mình tra trên PyPI ngày 19/11/2026 và cài thử trên máy Linux của mình bằng Python 3.11.18. **Chưa chạy thử trên Windows**; task T01 sẽ xác nhận trên máy bạn.

Python: dùng **3.11.9**. Đây là bản 3.11 cuối cùng có bộ cài Windows trên python.org; các bản 3.11.10 đến 3.11.18 chỉ phát hành mã nguồn [Đã kiểm chứng trên python.org/ftp/python].

### 4.1. Lõi ứng dụng (`requirements/base.txt`)

| Gói | Phiên bản đề xuất | Lý do / ghi chú | License |
|---|---|---|---|
| PySide6 | 6.12.0 | Có wheel `cp310-abi3-win_amd64` [Đã kiểm chứng]. Có `QtPdf`/`QtPdfWidgets` để hiện trang PDF | LGPL-3.0 / GPL |
| PyMuPDF | 2.1 | Wheel `cp311-abi3-win_amd64` [Đã kiểm chứng]. Lưu ý license AGPL (xem `05-rui-ro.md`, R08) | AGPL-3.0 hoặc thương mại |
| python-docx | 1.2.0 | Thuần Python | MIT |
| python-pptx | 1.0.2 | Thuần Python | MIT |
| underthesea | 9.5.0 | Thuần Python, cần `underthesea_core` 3.3.2 (có wheel `cp311-win_amd64`) [Đã kiểm chứng]. `word_tokenize` chạy offline, không tải model [Đã chạy thử trên Linux] | Apache-2.0 |
| sentence-transformers | 6.3.0 | Bản 6.x đổi đường dẫn import (`sentence_transformers.sentence_transformer.losses`...), đường dẫn cũ báo DeprecationWarning [Đã chạy thử] | Apache-2.0 |
| transformers | 5.23.0 | Kéo theo bởi sentence-transformers | Apache-2.0 |
| torch | 2.14.1 (bản CPU cho app) | 2.14.1 có cả wheel CPU lẫn `+cu126` cho `cp311-win_amd64` [Đã kiểm chứng]; 2.15.0 chưa có bản cu126 cho Windows trên index của PyTorch lúc tra | BSD-3 |
| faiss-cpu | 1.16.0 | Có wheel `cp311-win_amd64` [Đã kiểm chứng] | MIT |
| numpy | ~~2.4.6~~ → **2.5.5** | numpy 2.5.x yêu cầu Python ≥ 3.12; nay đã dùng 3.12 (ADR 0001) | BSD-3 |
| llama-cpp-python | 0.3.36 | PyPI chỉ có mã nguồn; dùng wheel dựng sẵn từ index của tác giả (`/whl/cpu`, `/whl/cu125`, `/whl/vulkan`). 0.3.36 có đủ cả ba bản cho Windows [Đã kiểm chứng] | MIT |
| huggingface-hub | 2.4.0 | Chỉ dùng trong script tải model, không dùng lúc app chạy | Apache-2.0 |
| psutil | 7.2.2 | Đo RAM | BSD-3 |
| nvidia-ml-py | 13.615.71 | Đo VRAM qua NVML | BSD |

SQLite FTS5: bản Python cho Windows của python.org biên dịch SQLite với `SQLITE_ENABLE_FTS5` (thấy trong `PCbuild/sqlite3.vcxproj` của nhánh 3.11) [Đã kiểm chứng trong mã nguồn CPython]. T01 vẫn chạy lệnh tạo bảng FTS5 để xác nhận.

### 4.2. GPU cho LLM (chọn một, cài theo `requirements/gpu-*.txt`)

| Phương án | Lệnh cài | Cần thêm gì trên máy |
|---|---|---|
| CUDA 12.5 | `pip install llama-cpp-python==0.3.36 --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cu125` | Driver NVIDIA ≥ 555.85 (hoặc ≥ 525 theo cơ chế tương thích minor version), **CUDA runtime DLL** (`cudart64_12.dll`, `cublas64_12.dll`, `cublasLt64_12.dll`) vì wheel không đóng kèm [Đã kiểm chứng bằng cách đọc bảng import của DLL] |
| Vulkan | `pip install llama-cpp-python==0.3.36 --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/vulkan` | Chỉ cần `vulkan-1.dll`, thường do driver GPU cài sẵn [Đã kiểm chứng bảng import]. Wheel chỉ 42 MB so với 594 MB của bản CUDA |
| CPU | `... /whl/cpu` | Không cần gì thêm. Chậm hơn |

Cả ba đều cần **Microsoft Visual C++ Redistributable 2015–2022 x64** (`MSVCP140.dll`, `VCOMP140.dll`).

### 4.3. Phát triển và đóng gói (`requirements/dev.txt`)

| Gói | Phiên bản | Ghi chú |
|---|---|---|
| pytest | 9.2.0 | |
| pytest-qt | 4.5.0 | Test giao diện PySide6 |
| pyinstaller | 6.22.3 | Chế độ thư mục (`onedir`) |
| ruff | bản mới nhất | Lint và format |

### 4.4. Huấn luyện (`requirements/train.txt`, dùng trên Colab/Kaggle hoặc máy bạn)

sentence-transformers 6.3.0, datasets 5.2.0, accelerate 1.16.0, torch theo môi trường (Colab/Kaggle có sẵn; máy bạn dùng `+cu126`).

### 4.5. Model

| Vai trò | Repo | Tệp | Dung lượng | License |
|---|---|---|---|---|
| LLM chính | `unsloth/Qwen3-1.7B-GGUF` | `Qwen3-1.7B-Q4_K_M.gguf` | 1,11 GB | Apache-2.0 |
| LLM so sánh | `Qwen/Qwen3-4B-GGUF` | `Qwen3-4B-Q4_K_M.gguf` | 2,50 GB | Apache-2.0 |
| Embedding gốc | `intfloat/multilingual-e5-small` | safetensors | 471 MB, 384 chiều, tối đa 512 token | MIT |
| Embedding lớn để so sánh | `AITeamVN/Vietnamese_Embedding_v2` | safetensors | 2,3 GB, 1024 chiều, 568 triệu tham số | Apache-2.0 |
| Reranker tuỳ chọn | `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` | safetensors | 471 MB, 118 triệu tham số | Apache-2.0 (dữ liệu train mMARCO) |

Repo chính thức `Qwen/Qwen3-1.7B-GGUF` **chỉ có bản Q8_0** (1,83 GB) [Đã kiểm chứng], nên bản Q4_K_M lấy từ unsloth. Phương án thay thế: tự lượng tử hoá từ Q8_0/BF16 bằng `llama-quantize`.

## 5. Giả định và câu hỏi mở

1. Giảng viên chấp nhận nộp mã nguồn kèm model tải riêng (model không nằm trong bài nộp). **Cần hỏi giảng viên.**
2. Tài liệu kiểm thử là bài giảng bạn được phép dùng cho mục đích học tập. Không đưa lên cloud.
3. GPU rời có driver NVIDIA cập nhật. Laptop có Optimus (màn hình chạy bằng GPU tích hợp) thì VRAM trống nhiều hơn [Ước tính, đo ở T01].
4. Bạn vừa học Python vừa làm, nên số giờ trong `04-danh-sach-task.md` đã cộng thêm thời gian học, nhưng vẫn là ước tính.
