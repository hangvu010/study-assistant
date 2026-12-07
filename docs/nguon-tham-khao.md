# Nguồn tham khảo (model, dataset, thư viện, dự án)

Tất cả mục dưới đây mình đã kiểm tra là **tồn tại** ngày 19/11/2026, qua Hugging Face Hub API, GitHub API hoặc PyPI. License lấy từ metadata của repo; nếu repo không ghi license thì ghi "không ghi". Trước khi nộp bài, kiểm tra lại license trên trang gốc.

## 1. Model

| Vai trò | Repo | License | Ghi chú đã kiểm chứng |
|---|---|---|---|
| LLM chính | [unsloth/Qwen3-1.7B-GGUF](https://huggingface.co/unsloth/Qwen3-1.7B-GGUF) | Apache-2.0 | Có `Qwen3-1.7B-Q4_K_M.gguf` 1.107.409.472 byte. Đã chạy thử bằng llama-cpp-python 0.3.36 (CPU) |
| LLM (bản gốc, tham khảo) | [Qwen/Qwen3-1.7B-GGUF](https://huggingface.co/Qwen/Qwen3-1.7B-GGUF) | Apache-2.0 | **Chỉ có Q8_0** (1,83 GB) |
| Trọng số gốc | [Qwen/Qwen3-1.7B](https://huggingface.co/Qwen/Qwen3-1.7B) | Apache-2.0 | 28 layer, 8 KV head, head_dim 128; model card có mục Best Practices về sampling và `/no_think` |
| LLM so sánh | [Qwen/Qwen3-4B-GGUF](https://huggingface.co/Qwen/Qwen3-4B-GGUF) | Apache-2.0 | Có `Qwen3-4B-Q4_K_M.gguf` 2.497.280.256 byte; 36 layer |
| LLM so sánh (dự phòng) | [unsloth/Qwen3-4B-GGUF](https://huggingface.co/unsloth/Qwen3-4B-GGUF) | Apache-2.0 | Q4_K_M 2,5 GB |
| Tuỳ chọn | [Qwen/Qwen3-4B-Instruct-2507](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507), [unsloth/Qwen3-4B-Instruct-2507-GGUF](https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF) | Apache-2.0 | Bản 4B mới hơn, chỉ có chế độ không thinking |
| Embedding gốc | [intfloat/multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small) | MIT | 117,7 triệu tham số, 384 chiều, `max_seq_length` 512, có tag `vi`; cần tiền tố `query:`/`passage:` |
| Embedding lớn để so sánh | [AITeamVN/Vietnamese_Embedding_v2](https://huggingface.co/AITeamVN/Vietnamese_Embedding_v2) | Apache-2.0 | Fine-tune từ BGE-M3; 567,8 triệu tham số; 1024 chiều; tối đa 2048 token; tệp 2,3 GB |
| Tham khảo | [AITeamVN/Vietnamese_Embedding](https://huggingface.co/AITeamVN/Vietnamese_Embedding) | Apache-2.0 | Bản v1 |
| Tham khảo | [BAAI/bge-m3](https://huggingface.co/BAAI/bge-m3) | MIT | Model gốc của AITeamVN |
| Tham khảo | [bkai-foundation-models/vietnamese-bi-encoder](https://huggingface.co/bkai-foundation-models/vietnamese-bi-encoder) | Apache-2.0 | 135 triệu tham số |
| Reranker tuỳ chọn | [cross-encoder/mmarco-mMiniLMv2-L12-H384-v1](https://huggingface.co/cross-encoder/mmarco-mMiniLMv2-L12-H384-v1) | Apache-2.0 | **Đây là repo id chính xác.** 117,6 triệu tham số, có tag `vi`, train trên `unicamp-dl/mmarco` |
| Reranker thay thế | [AITeamVN/Vietnamese_Reranker](https://huggingface.co/AITeamVN/Vietnamese_Reranker) | Apache-2.0 | 567,8 triệu tham số, từ bge-reranker-v2-m3; nặng hơn nhiều |
| Reranker (Gemini gợi ý) | [Qwen/Qwen3-Reranker-0.6B](https://huggingface.co/Qwen/Qwen3-Reranker-0.6B) | Apache-2.0 | 595,8 triệu tham số; không dùng mặc định vì nặng gấp 5 lần mmarco |
| Sinh câu hỏi tiếng Việt (tham khảo) | [namngo/pipeline-vit5-viquad-qg](https://huggingface.co/namngo/pipeline-vit5-viquad-qg) | không ghi | Model của dự án ViQAG |
| Sinh câu hỏi tiếng Việt (tham khảo) | [shnl/vit5-vinewsqa-qg-ae](https://huggingface.co/shnl/vit5-vinewsqa-qg-ae) | MIT | Model của dự án ViQAG |
| Không dùng (Gemini gợi ý) | [ibm-granite/granite-docling-258M](https://huggingface.co/ibm-granite/granite-docling-258M) | Apache-2.0 | Bóc tách tài liệu bằng model thị giác; ngoài phạm vi tháng này |

## 2. Dataset

| Dataset | License | Trạng thái kiểm chứng | Dùng thế nào |
|---|---|---|---|
| **ViQAG** (Gemini nhắc tới "ViQAG/datasets") | – | **Không tìm thấy dataset công khai.** Tổ chức [huggingface.co/ViQAG](https://huggingface.co/ViQAG) có tồn tại nhưng **0 dataset, 0 model** công khai. Có repo mã nguồn [Shaun-le/ViQAG](https://github.com/Shaun-le/ViQAG) (MIT) đi kèm bài báo "Towards Vietnamese Question and Answer Generation: An Empirical Study" (ACM, DOI 10.1145/3675781) | Không dùng làm dữ liệu. Có thể trích dẫn bài báo ở phần tổng quan |
| [taidng/UIT-ViQuAD2.0](https://huggingface.co/datasets/taidng/UIT-ViQuAD2.0) | **không ghi** trên HF | Tồn tại: train 28.454, validation 3.814, test 7.301 dòng; có cột `is_impossible` (câu không có đáp án); nguồn là Wikipedia tiếng Việt; tác giả gốc là nhóm UIT NLP ([bài COLING 2020](https://aclanthology.org/2020.coling-main.233/), [shared task](https://arxiv.org/abs/2203.11400)) | Chỉ dùng **cục bộ** làm bộ kiểm tra phụ cho embedding và cho cách xử lý câu không có đáp án. Không dùng thay benchmark 200 câu (khác lĩnh vực). Hỏi điều khoản ở [nlp.uit.edu.vn/datasets](https://nlp.uit.edu.vn/datasets) trước khi phân phối |
| [allenai/qasper](https://huggingface.co/datasets/allenai/qasper) | CC BY 4.0 | Tồn tại | Tiếng Anh; chỉ tham khảo cách tổ chức bộ câu hỏi trên tài liệu học thuật |
| [unicamp-dl/mmarco](https://huggingface.co/datasets/unicamp-dl/mmarco) | không ghi trên HF | Tồn tại | Dữ liệu train của reranker mmarco; không dùng trực tiếp. mMARCO dịch từ MS MARCO; mình chưa kiểm tra điều khoản của MS MARCO |
| Các bản phái sinh của ViQuAD (ví dụ [kornwtp/viquad2.0-vie-qaretrieval](https://huggingface.co/datasets/kornwtp/viquad2.0-vie-qaretrieval)) | không ghi | Tồn tại | Không dùng; chỉ ghi nhận |

Kết luận: **không có bộ benchmark RAG tiếng Việt cho tài liệu môn học** dùng được ngay. Bộ 200 câu tự viết là đóng góp chính về đánh giá; UIT-ViQuAD2.0 chỉ là bộ kiểm tra phụ.

## 3. Thư viện

| Thư viện | Phiên bản tra được (19/11/2026) | License | Liên kết |
|---|---|---|---|
| PySide6 (Qt for Python) | 6.12.0 | LGPL-3.0 hoặc GPL-2.0/3.0 | [PyPI](https://pypi.org/project/PySide6/), [QPdfView](https://doc.qt.io/qtforpython-6/PySide6/QtPdfWidgets/QPdfView.html) |
| PyMuPDF | 2.1 | **AGPL-3.0** hoặc thương mại (Artifex) | [GitHub](https://github.com/pymupdf/PyMuPDF), [Licensing](https://artifex.com/licensing). Xem `05-rui-ro.md` R08 |
| pypdfium2 (phương án thay) | 5.15.2 | Apache-2.0 / BSD-3 | [PyPI](https://pypi.org/project/pypdfium2/) |
| python-docx | 1.2.0 | MIT | [GitHub](https://github.com/python-openxml/python-docx) |
| python-pptx | 1.0.2 | MIT | [GitHub](https://github.com/scanny/python-pptx) |
| underthesea | 9.5.0 (+ underthesea_core 3.3.2) | Apache-2.0 | [GitHub](https://github.com/undertheseanlp/underthesea) |
| sentence-transformers | 6.3.0 | Apache-2.0 | [GitHub](https://github.com/huggingface/sentence-transformers) (đã chuyển từ UKPLab sang tổ chức huggingface) |
| transformers | 5.23.0 | Apache-2.0 | [PyPI](https://pypi.org/project/transformers/) |
| PyTorch | 2.14.1 (CPU, cu126) / 2.15.0 | BSD-3 | [PyPI](https://pypi.org/project/torch/) |
| faiss-cpu | 1.16.0 | MIT | [GitHub](https://github.com/facebookresearch/faiss), [PyPI](https://pypi.org/project/faiss-cpu/) |
| llama-cpp-python | 0.3.36 / 0.3.37 | MIT | [GitHub](https://github.com/abetlen/llama-cpp-python) |
| llama.cpp | – | MIT | [GitHub](https://github.com/ggml-org/llama.cpp) |
| SQLite FTS5 | đi kèm Python | Public domain | [FTS5](https://www.sqlite.org/fts5.html) |
| numpy | 2.5.5 (Python 3.12; trước đây 2.4.6 cho 3.11) | BSD-3 | [PyPI](https://pypi.org/project/numpy/) |
| PyInstaller | 6.22.3 | GPL-2.0 có ngoại lệ bootloader (được đóng gói phần mềm theo license bất kỳ) | [GitHub](https://github.com/pyinstaller/pyinstaller), [Common issues](https://pyinstaller.org/en/stable/common-issues-and-pitfalls.html) |
| pytest / pytest-qt | 9.2.0 / 4.5.0 | MIT / MIT | [pytest-qt](https://github.com/pytest-dev/pytest-qt) |
| psutil / nvidia-ml-py | 7.2.2 / 13.615.71 | BSD-3 / BSD | [PyPI psutil](https://pypi.org/project/psutil/), [PyPI nvidia-ml-py](https://pypi.org/project/nvidia-ml-py/) |
| datasets / accelerate | 5.2.0 / 1.16.0 | Apache-2.0 | Cho training |
| Lucide (lucide-static) | 1.88.0, 18 file SVG chép vào `src/study_assistant/ui/icons/` | ISC (giữ file LICENSE-lucide.txt) | [lucide.dev](https://lucide.dev), [GitHub](https://github.com/lucide-icons/lucide) |
| google-colab-cli | 0.8.0 (Python ≥ 3.12, chỉ Linux/macOS) | Apache-2.0 | [GitHub](https://github.com/googlecolab/google-colab-cli) |

## 4. Dự án mã nguồn mở để tham khảo

| Dự án | License | Sao (19/11/2026) | Học được gì | Lưu ý |
|---|---|---|---|---|
| [lfnovo/open-notebook](https://github.com/lfnovo/open-notebook) | MIT | khoảng 42 nghìn | Mô hình notebook/nguồn/ghi chú giống NotebookLM, cách tổ chức trích dẫn | Ứng dụng web; chỉ tham khảo thiết kế |
| [Mintplex-Labs/anything-llm](https://github.com/Mintplex-Labs/anything-llm) | MIT | khoảng 68 nghìn | "Workspace" tách biệt tài liệu (giống notebook), quản lý model cục bộ | Viết bằng JavaScript; chỉ tham khảo |
| [Cinnamon/kotaemon](https://github.com/Cinnamon/kotaemon) | Apache-2.0 | khoảng 26 nghìn | RAG lai (từ khoá + vector + rerank), xem trích dẫn kèm vị trí trong PDF | Python; đọc được code tham khảo |
| [khoj-ai/khoj](https://github.com/khoj-ai/khoj) | **AGPL-3.0** | khoảng 38 nghìn | Tìm kiếm tài liệu cá nhân, chạy LLM cục bộ | Nếu sao chép code thì dự án phải theo AGPL; chỉ tham khảo ý tưởng |
| [amosblomqvist/learnharness](https://github.com/amosblomqvist/learnharness) | **AGPL-3.0** | chưa ghi | Sư phạm cho chế độ dạy: đo trước khi dạy, lộ trình người học duyệt, giảng một bước có nguồn, kiểm tra ngay, luyện xen kẽ | Chỉ học ý tưởng; không chép code hay prompt (xem 4.2) |

Quy tắc: tham khảo ý tưởng và kiến trúc, không sao chép code. Đoạn nào lấy cảm hứng trực tiếp thì ghi nguồn trong comment và trong báo cáo.

### 4.1. Ý tưởng đã dùng trong code MVP (25/11/2026)

Không sao chép dòng code nào từ các dự án dưới đây; chỉ mượn **ý tưởng thiết kế** (theo mô tả công khai trong README/tài liệu của họ) rồi tự viết lại bằng Python, gọn hơn. License kiểm tra lại qua GitHub API ngày 25/11/2026.

| Ý tưởng | Dùng ở đâu trong code | Lấy cảm hứng từ | License |
|---|---|---|---|
| Mỗi "notebook" là một không gian tài liệu riêng, hỏi trong notebook nào chỉ tìm trong notebook đó | `notebook_id` ở `chunks`, lọc trong `index/fts.py`; mỗi notebook một file FAISS (`index/faiss_store.py`) | [lfnovo/open-notebook](https://github.com/lfnovo/open-notebook) (notebook/nguồn) và [Mintplex-Labs/anything-llm](https://github.com/Mintplex-Labs/anything-llm) (workspace) | MIT / MIT |
| Tìm kiếm lai: từ khoá + vector rồi hợp nhất | `retrieval/pipeline.py`, `retrieval/fusion.py` (RRF) | [Cinnamon/kotaemon](https://github.com/Cinnamon/kotaemon) (hybrid full-text + vector retrieval) | Apache-2.0 |
| Trích dẫn hiển thị tên tài liệu + vị trí trang | `core/types.py` `Source.page_label()`, `llm/citations.py` | Kotaemon và Open Notebook (câu trả lời có trích dẫn tới nguồn) | Apache-2.0 / MIT |
| Ngưỡng độ tương đồng: không đủ giống thì không trả lời | `MIN_DENSE_SCORE` trong `config.py`, lớp từ chối 1 trong `pipeline.py` | AnythingLLM (thiết lập "similarity threshold" và chế độ chỉ trả lời từ tài liệu của workspace) | MIT |
| Ưu tiên chạy cục bộ, LLM offline qua llama.cpp | `llm/engine.py` | [khoj-ai/khoj](https://github.com/khoj-ai/khoj) (trợ lý tài liệu cá nhân chạy LLM cục bộ) | **AGPL-3.0**: chỉ mượn ý tưởng, tuyệt đối không chép code |

Công thức RRF: Cormack, Clarke, Büttcher (2009), "Reciprocal Rank Fusion outperforms Condorcet and individual Rank Learning Methods", SIGIR. Khuôn ChatML và khối `<think></think>` rỗng: model card [Qwen/Qwen3-1.7B](https://huggingface.co/Qwen/Qwen3-1.7B). Tiền tố `query:`/`passage:`: model card [intfloat/multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small).

### 4.2. Ý tưởng dùng cho chế độ "Học cùng trợ lý" (C2, 07/12/2026)

Không sao chép dòng code hay prompt nào. Prompt tự viết bằng tiếng Việt; máy trạng thái tự viết lại, gọn hơn cho model 1.7B (code quyết định, model chỉ viết chữ theo khuôn JSON).

| Ý tưởng | Dùng ở đâu trong code | Lấy cảm hứng từ | License |
|---|---|---|---|
| Đo trước khi dạy, lộ trình cho người học duyệt, dạy từng ý có nguồn, câu kiểm tra ngay sau khi giảng, giảng lại khi sai, luyện cuối buổi | `tutor/machine.py`, `ui/tutor_pane.py` | [LearnHarness](https://github.com/amosblomqvist/learnharness) | **AGPL-3.0**: chỉ ý tưởng |
| Lặp lại ngắt quãng SM-2 | `tutor/srs.py` | P. A. Wozniak (1990), thuật toán SuperMemo 2, mô tả công khai tại supermemo.com | Thuật toán, không phải code |
| Đầu ra JSON ép bằng ngữ pháp GBNF | `tutor/prompts.py` | Tài liệu grammar của llama.cpp | MIT |

## 5. Tài liệu kỹ thuật đã dùng để kiểm chứng

- llama-cpp-python: [README cài đặt](https://github.com/abetlen/llama-cpp-python#installation), [index wheel](https://abetlen.github.io/llama-cpp-python/whl/), [workflow build CUDA](https://github.com/abetlen/llama-cpp-python/blob/main/.github/workflows/build-wheels-cuda.yaml), [issue #1150](https://github.com/abetlen/llama-cpp-python/issues/1150), [issue #1280](https://github.com/abetlen/llama-cpp-python/issues/1280)
- NVIDIA: [CUDA Toolkit release notes – bảng driver](https://docs.nvidia.com/cuda/cuda-toolkit-release-notes/index.html), [CUDA GPUs – compute capability](https://developer.nvidia.com/cuda-gpus)
- CPython: [PCbuild/sqlite3.vcxproj (3.11)](https://github.com/python/cpython/blob/3.11/PCbuild/sqlite3.vcxproj), [python.org/ftp/python/3.11.9](https://www.python.org/ftp/python/3.11.9/)
- Colab: [FAQ](https://research.google.com/colaboratory/faq.html), [Colab CLI – session management](https://github.com/googlecolab/google-colab-cli/blob/main/docs/01_session_management.md)
- Kaggle: [Notebooks docs](https://www.kaggle.com/docs/notebooks), [Efficient GPU usage](https://www.kaggle.com/docs/efficient-gpu-usage)
- PyMuPDF: [Artifex licensing](https://artifex.com/licensing), [PyMuPDF licensing](https://pymupdf.io/licensing), [thảo luận #5016](https://github.com/pymupdf/PyMuPDF/discussions/5016)
- Bản đánh giá đề tài của Gemini (nội bộ): `/workspace/gemini_review.txt`

## 6. Những thứ chưa kiểm chứng được

- Mọi thứ chạy trên **Windows 11 của bạn** (mình chỉ chạy thử trên Linux): FTS5, underthesea, faiss, llama-cpp-python bản CUDA và Vulkan, QPdfView, PyInstaller.
- VRAM thực tế còn trống trên GTX 1650 Max-Q, và tốc độ của Qwen3-1.7B/4B trên GPU.
- Điều khoản sử dụng của UIT-ViQuAD2.0, mMARCO và MS MARCO.
- Kaggle có thật sự đã bỏ P100 hay không (chỉ có nguồn không chính thức).
- Colab CLI có chạy được trong WSL với tài khoản miễn phí hay không.
