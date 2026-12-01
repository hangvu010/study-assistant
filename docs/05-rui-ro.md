# 05. Rủi ro tương thích và cách giảm thiểu

Máy mục tiêu: Windows 11, i5-11400H, GTX 1650 Max-Q 4 GB, RAM 8 GB.

Cách đọc: **[Đã kiểm chứng]** = mình đã tra nguồn hoặc chạy thử (nguồn ở cuối mỗi mục). **[Ước tính]** = suy ra bằng tính toán, chưa đo trên máy bạn. **[Đo trên box]** = mình đo trên máy chủ Linux của mình (Xeon 8 vCPU, không GPU), chỉ để tham khảo vì khác phần cứng của bạn.

Mọi con số [Ước tính] sẽ được thay bằng số đo thật ở T01, T10 và T28.

## Bảng tóm tắt

| Mã | Rủi ro | Khả năng | Ảnh hưởng | Hướng xử lý chính |
|---|---|---|---|---|
| R01 | ~~llama-cpp-python bản CUDA không nạp được trên Windows vì thiếu DLL CUDA~~ **ĐÃ ĐÓNG 01/12** | – | – | Dùng Vulkan. Số đo Windows nằm ở `eval/results/mvp_VuNguyenHa_win11_*.json` |
| R02 | Qwen3-4B Q4 không vừa hết 4 GB VRAM ở ctx 4096 | Trung bình | Trung bình | Đẩy một phần layer lên GPU, KV cache q8_0, hoặc ctx 3072 khi so sánh |
| R03 | RAM 8 GB không đủ khi nhiều thành phần cùng chạy | Trung bình | Cao | Ngân sách RAM, ModelManager, embedding chạy CPU, model lớn chỉ trong script |
| R04 | FTS5 cấu hình mặc định làm hỏng tìm kiếm tiếng Việt | Cao nếu để mặc định | Cao | `remove_diacritics 0 tokenchars '_'` |
| R05 | underthesea trên Windows | Thấp | Trung bình | Có wheel `underthesea_core` cho cp311-win_amd64 |
| R06 | faiss-cpu trên Windows | Thấp | Trung bình | Có wheel cp311-win_amd64 |
| R07 | PySide6 + PyInstaller: thiếu DLL, plugin Qt, crash khi không có console, dung lượng lớn | Cao | Trung bình | onedir, hook riêng, test trên máy sạch sớm |
| R08 | PyMuPDF dùng license AGPL-3.0 | Chắc chắn | Trung bình | Đặt dự án theo AGPL hoặc thay bằng pypdfium2 sau interface |
| R09 | ~~Fine-tune trên cloud mâu thuẫn quy tắc "không đưa tài liệu lên cloud"~~ **ĐÃ ĐÓNG 25/11** | – | – | Vũ Hà chốt: quy tắc chỉ áp dụng cho app cuối; lúc phát triển được train trên Kaggle (chính)/Colab. Xem ADR 0002 |
| R10 | Colab CLI không chạy trên Windows; Colab miễn phí cấm SSH | Chắc chắn | Thấp | Dùng trong WSL với `colab run`/`exec`, hoặc dùng notebook; ưu tiên Kaggle |
| R11 | Nhiệt độ 0,3–0,5 thấp hơn khuyến nghị của Qwen (0,7) cho chế độ không thinking | Trung bình | Thấp | Giữ spec, thêm một phép thử nhỏ 0,4 so với 0,7 |
| R12 | Repo Qwen chính thức không có bản 1.7B Q4_K_M | Chắc chắn | Thấp | Dùng bản của unsloth hoặc tự lượng tử hoá |
| R13 | Chất lượng tiếng Việt của Qwen3-1.7B thấp (lẫn tiếng Trung/Anh, bịa) | Trung bình | Cao | Prompt chặt, từ chối khi thiếu bằng chứng, đo bằng benchmark |
| R14 | Khối lượng việc khoảng 162 giờ trong 4 tuần | Cao | Cao | Cổng MVP, cắt theo ưu tiên, đo tiến độ hằng tuần |
| R15 | Văn bản PDF tiếng Việt trích ra lỗi (NFD, font cũ TCVN3/VNI, PDF scan) | Trung bình | Trung bình | Chuẩn hoá NFC, phát hiện và báo lỗi, không đoán |

---

## R01. llama-cpp-python trên Windows: bỏ CUDA, dùng Vulkan

**Đã đóng 01/12/2026 [Đo trên máy Vũ Hà].** Không cài `requirements/gpu-cuda.txt`.

Số đo cổng MVP, llama-cpp-python 0.3.36, cùng PDF mẫu và 13 câu:

| | CPU | Vulkan |
|---|---|---|
| File | `eval/results/mvp_VuNguyenHa_win11_cpu.json` | `eval/results/mvp_VuNguyenHa_win11_vulkan.json` |
| Trung vị thời gian câu | 15,1 giây | 2,2 giây |
| Trung vị tới token đầu | 10,2 giây | 1,26 giây |
| RAM đỉnh | 2167 MB | 1524 MB |
| Trang đúng / từ chối đúng | 10/10 và 3/3 | 10/10 và 3/3 |

Câu Vulkan đầu sinh mất 11,2 giây (`total_ms` của `q01`); các câu sau 1,2–5,6 giây. App khởi động model ngầm lúc mở cửa sổ để giảm khoản đó.

ggml-vulkan trên máy này thấy hai thiết bị: 0 = Intel UHD (`uma: 1`), 1 = GTX 1650 Max-Q (`uma: 0`). App lọc bằng `GGML_VK_VISIBLE_DEVICES` để chỉ để GPU rời. `SA_VK_DEVICE=cpu` hoặc lỗi lúc đẩy layer thì chạy `n_gpu_layers=0` trong cùng bản Vulkan. Nếu chính DLL Vulkan không nạp được, gỡ và cài `requirements/cpu.txt`.

**Vì sao không dùng CUDA [Đã kiểm chứng, phần wheel vẫn đúng]:**
- Wheel `cu125` không kèm `cudart64_12.dll`, `cublas64_12.dll`, `cublasLt64_12.dll`. `ggml.dll` móc thẳng `ggml-cuda.dll`, nên thiếu DLL là **cả thư viện không nạp**, kể cả `n_gpu_layers=0`. Không có đường lui CPU trong cùng bản cài.
- Wheel Vulkan chỉ cần `vulkan-1.dll` do driver GPU cài sẵn, và trên GTX 1650 đã nhanh hơn CPU.

Phần dưới đây là ghi chép lúc còn phân vân CUDA với Vulkan. Giữ để biết nguồn, không phải hướng cài nữa.

### Ghi chép cũ (trước 01/12)

**Hiện trạng [Đã kiểm chứng]:**
- PyPI chỉ có mã nguồn của llama-cpp-python 0.3.37 (phát hành 15/11/2026), không có wheel. Nếu `pip install llama-cpp-python` thường, máy sẽ phải tự biên dịch bằng Visual Studio + CMake (và CUDA Toolkit nếu muốn GPU). Việc này rất dễ lỗi trên Windows.
- Tác giả có index wheel dựng sẵn: `https://abetlen.github.io/llama-cpp-python/whl/<backend>`. Lúc tra, có wheel Windows `py3-none-win_amd64` cho:
  - `cpu`: tới 0.3.36
  - `cu125` (CUDA 12.5), `cu130` (CUDA 13.0), `vulkan`: tới 0.3.37
  - `cu121`–`cu124`: chỉ có bản cũ 0.3.4
- README ghi: wheel CUDA 12 cần GPU có compute capability ≥ 6.0; wheel CUDA 13 cần ≥ 7.5. GTX 1650 (Turing) có compute capability 7.5, nên dùng được cả hai.
- Mình tải wheel `cu125` 0.3.37 (594 MB) và mở ra kiểm tra:
  - `ggml-cuda.dll` (1,1 GB) có mã máy cho `sm_75` (cùng với 60, 61, 70, 80, 86, 89, 90).
  - Bảng import của `ggml-cuda.dll` cần `cudart64_12.dll`, `cublas64_12.dll`, `cublasLt64_12.dll` và `nvcuda.dll`. **Ba DLL đầu không có trong wheel**, phải cài CUDA Toolkit/Runtime 12.x hoặc đặt các DLL đó cạnh app.
  - `ggml.dll` liên kết trực tiếp với `ggml-cuda.dll`. Vì vậy nếu thiếu DLL CUDA, **cả thư viện không nạp được**, kể cả khi đặt `n_gpu_layers=0`. Không có đường lui CPU tự động trong cùng một bản cài.
- Wheel `vulkan` 0.3.37 chỉ 42 MB; `ggml-vulkan.dll` chỉ cần `vulkan-1.dll`, thường do driver GPU cài sẵn.
- Driver: CUDA 12.5 tương ứng driver Windows ≥ 555.85; theo cơ chế tương thích minor version, ứng dụng CUDA 12.x chạy được với driver ≥ 525. CUDA 13.x cần driver ≥ 580.
- Lỗi thường gặp trên Windows là `RuntimeError: Failed to load shared library ...llama.dll ... (or one of its dependencies)`. Issue #1150 và #1280 trên GitHub cho thấy nguyên nhân hay gặp nhất là thiếu CUDA Toolkit.

**Hướng xử lý (đã chốt):**
1. Cài `requirements/gpu-vulkan.txt`. Không cài CUDA.
2. `check_env.py` in thiết bị LLM sẽ dùng (GPU rời nếu có).
3. Đường lui: `SA_VK_DEVICE=cpu`, hoặc gỡ Vulkan rồi cài `requirements/cpu.txt` khi DLL không nạp.

**Hiệu năng CPU [Đo trên box]:** Qwen3-1.7B Q4_K_M, ctx 4096, 6 luồng: xử lý prompt khoảng 196 token/s, sinh khoảng 27,6 token/s, RSS 2,25 GB. CPU i5-11400H khác Xeon của box, nên chỉ coi đây là bằng chứng "CPU chạy được", không dùng cho báo cáo.

Nguồn: [README llama-cpp-python](https://github.com/abetlen/llama-cpp-python#installation), [index wheel cu125](https://abetlen.github.io/llama-cpp-python/whl/cu125/llama-cpp-python/), [index wheel vulkan](https://abetlen.github.io/llama-cpp-python/whl/vulkan/llama-cpp-python/), [workflow build CUDA](https://github.com/abetlen/llama-cpp-python/blob/main/.github/workflows/build-wheels-cuda.yaml), [bảng driver CUDA](https://docs.nvidia.com/cuda/cuda-toolkit-release-notes/index.html), [issue #1150](https://github.com/abetlen/llama-cpp-python/issues/1150), [issue #1280](https://github.com/abetlen/llama-cpp-python/issues/1280), [danh sách compute capability](https://developer.nvidia.com/cuda-gpus).

## R02. VRAM 4 GB: Qwen3-1.7B và Qwen3-4B

**Dữ liệu đầu vào [Đã kiểm chứng]:**

| | Qwen3-1.7B | Qwen3-4B |
|---|---|---|
| Số layer | 28 | 36 |
| KV head × head_dim | 8 × 128 | 8 × 128 |
| Tệp Q4_K_M | 1.107.409.472 byte (unsloth) | 2.497.280.256 byte (Qwen chính thức) |
| Model buffer khi nạp | 1043,7 MiB [Đo trên box] | – |
| KV cache f16, ctx 4096 | 448 MiB [Đo trên box, khớp công thức] | 576 MiB [Tính: 2 × 36 × 8 × 128 × 2 byte × 4096] |

**Ước tính VRAM khi đưa toàn bộ lên GPU [Ước tính]:**

| Thành phần | 1.7B | 4B |
|---|---|---|
| Trọng số | khoảng 1,02 GiB | khoảng 2,33 GiB |
| KV cache (f16, 4096) | 0,44 GiB | 0,56 GiB |
| Compute buffer | 0,2–0,5 GiB | 0,2–0,5 GiB |
| CUDA context + driver | khoảng 0,3 GiB | khoảng 0,3 GiB |
| **Tổng** | **khoảng 2,0–2,3 GiB** | **khoảng 3,4–3,7 GiB** |

Mỗi layer của 1.7B nặng khoảng 29 MiB, của 4B khoảng 58 MiB [Ước tính: lấy tổng trọng số trừ phần embedding Q6_K rồi chia cho số layer].

**Kết luận:**
- **Qwen3-1.7B Q4_K_M:** gần như chắc chắn vừa cả 28/28 layer ở ctx 4096, còn dư khoảng 1,5 GB [Ước tính].
- **Qwen3-4B Q4_K_M:** sát giới hạn. Windows và các app khác cũng chiếm một phần VRAM, nhất là khi màn hình chạy bằng GPU rời. Khả năng cao phải để khoảng 4–8 layer ở CPU [Ước tính]. Cách xử lý, thử theo thứ tự:
  1. KV cache `q8_0` (cần `flash_attn=True`), giảm KV còn khoảng 288 MiB.
  2. Đẩy một phần: `n_gpu_layers` khoảng 28–32/36, chọn bằng `bench_llm.py` (quét từ 36 xuống tới khi không lỗi hết bộ nhớ).
  3. Giữ ctx 4096 để so sánh công bằng với 1.7B. Chỉ giảm ctx nếu bắt buộc, và ghi rõ trong báo cáo.
- 4B chỉ dùng để so sánh trong `run_generation.py`. Bảng so sánh phải ghi rõ số layer trên GPU, vì nó ảnh hưởng trực tiếp tới tok/s.
- Ghi chú: Qwen đã ra `Qwen3-4B-Instruct-2507` (chỉ có chế độ không thinking; unsloth có bản Q4_K_M 2,5 GB). Spec ghi Qwen3-4B, nên giữ Qwen3-4B (cùng thế hệ với 1.7B). Nếu còn thời gian, có thể thêm 2507 làm cột phụ.

Nguồn: [config Qwen3-1.7B](https://huggingface.co/Qwen/Qwen3-1.7B/blob/main/config.json), [config Qwen3-4B](https://huggingface.co/Qwen/Qwen3-4B/blob/main/config.json), [unsloth/Qwen3-1.7B-GGUF](https://huggingface.co/unsloth/Qwen3-1.7B-GGUF), [Qwen/Qwen3-4B-GGUF](https://huggingface.co/Qwen/Qwen3-4B-GGUF), [unsloth/Qwen3-4B-Instruct-2507-GGUF](https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF).

## R03. Ngân sách RAM 8 GB

| Thành phần | RAM | Nguồn số liệu |
|---|---|---|
| Windows 11 + dịch vụ nền + trình duyệt đóng | 2,5–3,5 GB | [Ước tính], đo ở T01 bằng Task Manager |
| Python + PySide6 (UI 3 cột) | 0,15–0,3 GB | [Ước tính] |
| torch (CPU) + transformers + e5-small đã nạp | 0,83 GB | [Đo trên box]: RSS 851 MB sau khi nạp |
| e5-small khi embedding batch 16 × 340 token | +0,16 GB | [Đo trên box]: RSS 1014 MB |
| FAISS Flat 384 chiều | 1,5 KB/vector → 10.000 chunk khoảng 15 MB | [Tính] |
| SQLite + FTS5 | < 0,1 GB | [Ước tính] |
| PyMuPDF khi đọc một PDF | 0,05–0,2 GB | [Ước tính] |
| Qwen3-1.7B chạy toàn bộ trên GPU (phần RAM host) | 0,3–0,6 GB | [Ước tính], đo ở T10 |
| Qwen3-1.7B chạy CPU (dự phòng) | 2,25 GB | [Đo trên box]: mmap 1044 MiB + CPU_REPACK 646 MiB + KV 448 MiB |
| Reranker mmarco (CPU, dùng chung torch) | khoảng 0,5 GB | [Ước tính]: tệp fp32 471 MB |
| Qwen3-4B đẩy một phần (chỉ khi đánh giá) | 0,6–1,5 GB | [Ước tính] |
| Vietnamese_Embedding_v2 (chỉ khi đánh giá) | khoảng 2,3 GB nếu fp32 trên CPU; khoảng 1,1 GB VRAM nếu fp16 trên GPU | [Tính]: 568 triệu tham số |

**Kịch bản dùng app bình thường** (LLM 1.7B trên GPU + e5 trên CPU + UI): app khoảng 1,5–2,2 GB, cộng hệ điều hành khoảng 3 GB → **khoảng 4,5–5,2 GB / 8 GB**. Ổn [Ước tính].

**Kịch bản CPU dự phòng** (+ reranker): app khoảng 3,5–4,2 GB → **khoảng 6,5–7,5 GB / 8 GB**. Sát giới hạn. Khi chạy ở chế độ CPU thì tắt reranker [Ước tính].

**Quy tắc:**
- `ModelManager` cấm nạp Vietnamese_Embedding_v2, Qwen3-4B hoặc reranker lớn cùng lúc với LLM khác.
- Script đánh giá chạy từng cấu hình trong một tiến trình riêng, để RAM được trả lại hết sau mỗi lần chạy.
- Đóng trình duyệt khi đo hiệu năng và ghi lại RAM trống trước khi đo.

## R04. SQLite FTS5 trên Python cho Windows và tiếng Việt

**[Đã kiểm chứng]:**
- File `PCbuild/sqlite3.vcxproj` của nhánh CPython 3.11 (dùng để dựng bản Windows) có `SQLITE_ENABLE_FTS4;SQLITE_ENABLE_FTS5`, nên FTS5 có sẵn trong `sqlite3` của python.org. T01 vẫn chạy thử `CREATE VIRTUAL TABLE ... USING fts5` để chắc chắn.
- Mình chạy thử: tokenizer mặc định `unicode61` **bỏ dấu**, nên tìm "ma" khớp cả "mà" và "má". Tài liệu SQLite xác nhận mặc định là `remove_diacritics 1`.
- Không có `tokenchars '_'` thì "thuật_toán" sau khi tách từ bị cắt lại thành hai token.

**Hướng xử lý:** `tokenize = "unicode61 remove_diacritics 0 tokenchars '_'"`, có test riêng ở T07. Thêm ghi chú: người dùng gõ không dấu sẽ không tìm được bằng BM25. Phần tìm theo ngữ nghĩa vẫn bù được một phần; có thể thêm cột không dấu ở P3.

Nguồn: [sqlite3.vcxproj nhánh 3.11](https://github.com/python/cpython/blob/3.11/PCbuild/sqlite3.vcxproj), [SQLite FTS5 – unicode61](https://www.sqlite.org/fts5.html#unicode61_tokenizer).

## R05. underthesea trên Windows

**[Đã kiểm chứng]:** underthesea 9.5.0 là wheel thuần Python (Python ≥ 3.10). Phần lõi `underthesea_core` 3.3.2 có wheel `cp311-cp311-win_amd64`. Mình chạy thử trên Linux, Python 3.11: `word_tokenize` hoạt động **mà không tải model nào** (không tạo `~/.underthesea`), import mất 0,8 giây, tách một câu mất 0,15 giây ở lần đầu [Đo trên box].

**Còn rủi ro:**
- Chưa chạy thử trên Windows (T01 kiểm tra).
- Bản 9.x kéo theo `huggingface-hub`, `requests`... Một số hàm khác của underthesea (không phải `word_tokenize`) có thể tải model từ mạng. Chỉ dùng `word_tokenize`, và test offline ở T07.
- PyInstaller phải gom cả dữ liệu của underthesea (file model CRF trong gói): dùng `collect_data_files("underthesea")` trong file `.spec`.

Nguồn: [PyPI underthesea](https://pypi.org/project/underthesea/), [PyPI underthesea-core](https://pypi.org/project/underthesea-core/#files), [GitHub underthesea](https://github.com/undertheseanlp/underthesea).

## R06. faiss-cpu trên Windows

**[Đã kiểm chứng]:** faiss-cpu 1.16.0 có wheel `cp311-cp311-win_amd64` (và các bản 1.15.x). Tìm kiếm Flat 20.000 vector 384 chiều mất khoảng 2 ms [Đo trên box]. Với vài nghìn đến vài chục nghìn chunk mỗi notebook, `IndexFlatIP` (tìm chính xác) là đủ, không cần IVF/HNSW.

**Lưu ý:** faiss đọc và ghi file bằng đường dẫn hệ điều hành. Đường dẫn Windows có ký tự tiếng Việt (ví dụ `C:\Users\Vũ Hà\...`) có thể lỗi [Ước tính, chưa thử]. Cách tránh: dùng `faiss.serialize_index` ra bytes rồi tự ghi bằng Python. Có test ở T09 với thư mục tên có dấu.

Nguồn: [PyPI faiss-cpu](https://pypi.org/project/faiss-cpu/#files).

## R07. PySide6 + PyInstaller

| Vấn đề | Cách xử lý |
|---|---|
| Thiếu DLL của `llama_cpp` (`llama_cpp/lib/*.dll`) sau khi đóng gói | Hook `collect_dynamic_libs("llama_cpp")`. Bản CUDA còn phải gom `cudart64_12.dll`, `cublas64_12.dll`, `cublasLt64_12.dll` |
| Exe chế độ `--windowed` có `sys.stdout`/`sys.stderr` là `None`; thư viện ghi log ra stderr (llama.cpp với `verbose=True`, thanh tiến độ tqdm) có thể làm crash | `logging_setup.py` thay stdout/stderr bằng file log; tắt `verbose` của Llama; tắt tqdm |
| `multiprocessing` trong exe chạy lại chính app nếu thiếu `freeze_support()` | Gọi `multiprocessing.freeze_support()` đầu `__main__`; hạn chế dùng multiprocessing trong app |
| Dung lượng lớn: torch CPU vài trăm MB; bản CUDA của llama thêm hơn 1 GB | Chế độ onedir; loại các module Qt không dùng (QtWebEngine, Qt3D...); cân nhắc bản Vulkan (R01) |
| Onefile giải nén vào thư mục tạm mỗi lần mở → khởi động chậm, dễ bị phần mềm diệt virus chặn | Dùng **onedir** |
| License LGPL của PySide6 | Onedir giữ DLL Qt tách rời, đáp ứng yêu cầu liên kết động của LGPL; ghi trong NOTICE |
| Đường dẫn model trong exe | `paths.py`: model đọc từ `models/` cạnh exe hoặc thư mục người dùng chọn, không nằm trong `_MEIPASS` |
| Hiện trang PDF | Dùng `QtPdfWidgets.QPdfView` (có trong PySide6) thay vì QtWebEngine nặng |

Nguồn: [PyInstaller – Common issues and pitfalls](https://pyinstaller.org/en/stable/common-issues-and-pitfalls.html), [QPdfView](https://doc.qt.io/qtforpython-6/PySide6/QtPdfWidgets/QPdfView.html), [issue llama.dll](https://github.com/abetlen/llama-cpp-python/issues/1280). Mình chưa đóng gói thử; T29 sẽ làm sớm (có thể làm thử một bản nhỏ ngay sau MVP) để tránh dồn lỗi vào cuối.

## R08. PyMuPDF dùng license AGPL-3.0

**[Đã kiểm chứng]:** PyMuPDF có hai license: AGPL-3.0 hoặc license thương mại của Artifex. Theo Artifex: nếu chỉ dùng riêng và không phân phối thì nghĩa vụ AGPL "nói chung không áp dụng". Khi **phân phối** chương trình (kể cả gửi exe cho người khác hoặc công khai repo kèm bản build), toàn bộ chương trình phải phát hành theo AGPL kèm mã nguồn.

**Ảnh hưởng tới đồ án:** nộp mã nguồn cho giảng viên và demo là dạng phân phối hẹp. Nếu repo công khai hoặc phát exe, dự án nên dùng license AGPL-3.0 (tương thích với MIT/Apache/LGPL của các thư viện còn lại). Mình không phải luật sư; đây là cách hiểu phổ biến, không phải tư vấn pháp lý.

**Hướng xử lý (giữ spec):**
- Mặc định: giữ PyMuPDF, đặt license dự án là **AGPL-3.0** và ghi rõ trong README.
- Phương án thay nếu bạn không muốn AGPL: `pypdfium2` (5.15.2, Apache-2.0/BSD-3) có trích văn bản theo trang. Vì loader PDF nằm sau interface `DocumentLoader`, việc thay chỉ ảnh hưởng một file. Chất lượng trích văn bản tiếng Việt của hai thư viện cần so trên fixture trước khi quyết định.

Nguồn: [Artifex Licensing](https://artifex.com/licensing), [PyMuPDF licensing](https://pymupdf.io/licensing), [thảo luận #5016](https://github.com/pymupdf/PyMuPDF/discussions/5016), [PyPI pypdfium2](https://pypi.org/project/pypdfium2/).

## R09. Fine-tune trên cloud mâu thuẫn quy tắc bảo vệ dữ liệu  ✅ ĐÃ ĐÓNG (25/11/2026)

**Quyết định của Vũ Hà (25/11):** quy tắc "không đưa dữ liệu cá nhân hay tài liệu có bản quyền lên cloud" chỉ áp dụng cho **app hoàn chỉnh của người dùng cuối**. Trong quá trình phát triển, giáo trình được dùng để train trên **Kaggle (nơi chính)** hoặc Colab. Xem `adr/0002-du-lieu-train-tren-cloud.md`. Phần phân tích bên dưới giữ lại để tham khảo lịch sử; đề xuất "train cục bộ" giờ chỉ còn là phương án dự phòng.

<details><summary>Phân tích ban đầu (19/11)</summary>


Spec yêu cầu hai điều cùng lúc: (a) cặp huấn luyện sinh từ **giáo trình môn học**, (b) train trên Colab/Kaggle. Nhưng spec cũng cấm đưa tài liệu có bản quyền hay tài liệu cá nhân lên cloud. Cặp (câu hỏi, đoạn văn) chứa nguyên văn đoạn giáo trình, nên đưa lên Colab/Kaggle là vi phạm quy tắc này.

**Đề xuất (không đổi công nghệ, chỉ đổi nơi chạy):**
1. **Dữ liệu từ giáo trình: train cục bộ trên GTX 1650.** e5-small chỉ có 118 triệu tham số; trọng số + gradient + trạng thái AdamW (fp32) khoảng 1,9 GB, phần activation với fp16 và `CachedMultipleNegativesRankingLoss` (mini-batch nhỏ) giữ được trong 4 GB [Ước tính, T22 chạy thử khói trước]. Với 2–5 nghìn cặp và 1–3 epoch, thời gian dự kiến từ vài phút tới khoảng một giờ [Ước tính]. Turing không hỗ trợ bf16, nên dùng fp16.
2. **Colab/Kaggle chỉ dùng cho dữ liệu có giấy phép mở hoặc tự viết**, ví dụ thí nghiệm phụ trên đoạn văn Wikipedia tiếng Việt (CC BY-SA) để thử siêu tham số. Lưu ý: bản mirror UIT-ViQuAD2.0 trên HF không ghi license (xem `nguon-tham-khao.md`), nên chỉ dùng để đánh giá cục bộ, không đưa vào thí nghiệm cloud khi chưa rõ điều khoản.
3. Nếu giảng viên cung cấp tài liệu theo giấy phép mở (OER) thì có thể train trên cloud, nhưng ghi rõ giấy phép trong `experiments.md`.

Chi tiết ở `06-chien-luoc-train.md`.

</details>

## R10. Google Colab CLI

**[Đã kiểm chứng ngày 19/11/2026]:**
- Repo `googlecolab/google-colab-cli` (Apache-2.0) là công cụ chính thức của Google. Gói `google-colab-cli` 0.8.0 trên PyPI yêu cầu **Python ≥ 3.12**.
- README ghi rõ: **chỉ hỗ trợ Linux và macOS, chưa hỗ trợ Windows.** Chạy trong WSL (Ubuntu) là hợp lý vì WSL là Linux, nhưng mình chưa thử trên WSL.
- Có các lệnh `colab new --gpu T4`, `colab run script.py` (tạo máy, chạy, lấy kết quả, tự huỷ), `colab exec`, `colab upload/download`, `colab ssh`. Tài liệu ghi T4 là "GPU tiêu chuẩn của bản miễn phí".
- FAQ của Colab ghi: với runtime miễn phí, các hoạt động sau **không được phép và có thể bị ngắt bất cứ lúc nào**: "remote control such as SSH shells", "bypassing the notebook UI to interact primarily via a web UI". Vì vậy **không dùng `colab ssh` với tài khoản miễn phí**. `colab run`/`exec` gửi code tới kernel; vì đây là công cụ chính thức nên có lẽ được chấp nhận, nhưng FAQ không nói rõ.
- Khi đăng nhập trong WSL, CLI dùng keyring của Linux (SecretService). WSL thường không có keyring mở sẵn; tài liệu gợi ý `--auth=adc` qua `gcloud`.

**Kết luận:** dùng được ở mức thử nghiệm trong WSL với `colab run`/`colab exec`, không dùng `ssh`. Không đặt tiến độ dự án phụ thuộc vào nó. Đường chính (sau ADR 0002): notebook Kaggle; Colab là dự phòng.

Nguồn: [README google-colab-cli](https://github.com/googlecolab/google-colab-cli), [Session management](https://github.com/googlecolab/google-colab-cli/blob/main/docs/01_session_management.md), [Colab FAQ](https://research.google.com/colaboratory/faq.html).

## R11. Nhiệt độ sinh

Model card Qwen3 khuyến nghị cho chế độ không thinking: `Temperature=0.7, TopP=0.8, TopK=20, MinP=0`, và `presence_penalty=1.5` với model lượng tử hoá để tránh lặp. Spec dùng 0,3–0,5. Nhiệt độ thấp phù hợp với hỏi đáp bám nguồn, nhưng Qwen cảnh báo giải mã quá "tham lam" có thể gây lặp. **Giữ spec (0,4)** và thêm một phép thử nhỏ trong T24: 50 câu với 0,4 so với 0,7, đo tỷ lệ lặp và độ đúng. Nguồn: [Qwen3-1.7B model card – Best Practices](https://huggingface.co/Qwen/Qwen3-1.7B#best-practices).

## R12. Nguồn file Qwen3-1.7B Q4_K_M

`Qwen/Qwen3-1.7B-GGUF` (chính thức) chỉ có `Qwen3-1.7B-Q8_0.gguf` (1,83 GB). Bản Q4_K_M có ở `unsloth/Qwen3-1.7B-GGUF` (1,11 GB, Apache-2.0). Dùng bản unsloth và ghi sha256 trong `models/manifest.json`. Phương án thay: tự lượng tử hoá từ BF16 bằng `llama-quantize` của llama.cpp. Qwen3-4B Q4_K_M có sẵn ở repo chính thức. Nguồn: [Qwen/Qwen3-1.7B-GGUF](https://huggingface.co/Qwen/Qwen3-1.7B-GGUF/tree/main), [unsloth/Qwen3-1.7B-GGUF](https://huggingface.co/unsloth/Qwen3-1.7B-GGUF/tree/main).

## R13. Chất lượng tiếng Việt của model nhỏ

Model card Qwen3 ghi hỗ trợ hơn 100 ngôn ngữ, nhưng không có số liệu riêng cho tiếng Việt ở cỡ 1.7B. Trong lần chạy thử trên box, với một đoạn nguồn tiếng Việt, 1.7B trả lời đúng và đúng định dạng trích dẫn `[Nguồn 1, trang 12]`; với câu hỏi ngoài nguồn thì từ chối đúng. Đó mới là **2 câu**, không đủ để kết luận gì. Cách giảm rủi ro: prompt hệ thống ngắn và chặt, yêu cầu trả lời bằng tiếng Việt, từ chối ở tầng truy hồi trước khi gọi LLM, kiểm tra trích dẫn. Đo bằng benchmark (T24).

## R14. Khối lượng công việc

Tổng ước tính khoảng 162 giờ trong 27 ngày, cao so với một sinh viên còn học môn khác. Cách giảm rủi ro: cổng MVP cuối W2; mỗi chủ nhật so tiến độ thực tế với `04-danh-sach-task.md`; cắt theo thứ tự P3 → P2 → thí nghiệm phụ P1.

## R15. Văn bản PDF tiếng Việt

- PDF có thể chứa ký tự tổ hợp (NFD). Chuẩn hoá NFC ngay sau khi trích, nếu không thì BM25 và embedding đều kém [Đã kiểm chứng: đây là hành vi chuẩn Unicode; test ở T05].
- PDF dùng font cũ (TCVN3/VNI) trích ra ký tự sai. Phát hiện bằng tỷ lệ ký tự tiếng Việt hợp lệ thấp, rồi báo cho người dùng. Không tự chuyển mã ở bản này.
- PDF scan không có lớp chữ: báo "cần OCR". OCR nằm ở hướng mở rộng.

## R13. (Mới, 25/11) Rủi ro phát hiện khi làm MVP

- **torch + faiss cùng nạp OpenMP trên Windows** [Chưa kiểm chứng trên Windows]: đã có báo cáo lỗi `OMP: Error #15 ... libiomp5md.dll already initialized` khi hai thư viện mang hai bản OpenMP khác nhau. Nếu gặp: thử đổi thứ tự import, hoặc tạm đặt `KMP_DUPLICATE_LIB_OK=TRUE` (chỉ để chạy thử, ghi lại trong CHANGELOG).
- **Ngưỡng từ chối `MIN_DENSE_SCORE = 0,80` mới chỉ hiệu chỉnh trên PDF mẫu 4 trang tự viết** (câu có đáp án: cosine thấp nhất 0,837; câu ngoài tài liệu: cao nhất 0,777, đo trên box). Với giáo trình thật có thể sai lệch → phải hiệu chỉnh lại trên benchmark 200 câu (T16/T18). Đổi bằng biến môi trường `SA_MIN_DENSE_SCORE`.
- **PySide6 kéo theo `pyside6-addons` + `webengine`** (vài trăm MB). Chưa ảnh hưởng chạy, nhưng làm bản exe nặng; xem xét chỉ dùng `PySide6-Essentials` + `PySide6-Addons` khi đóng gói (T29).
- **faiss.read_index/write_index lỗi với đường dẫn có dấu trên Windows** [Theo các báo cáo cộng đồng, chưa tự kiểm chứng]. Đã phòng: `faiss_store.py` đọc/ghi bằng Python rồi `serialize_index/deserialize_index`; có test với thư mục "Dữ liệu Hà Nội" (chạy xanh trên Linux).
