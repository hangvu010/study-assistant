# 03. Cấu trúc repository

Bố cục `src/` giúp test luôn chạy trên gói đã cài (`pip install -e .`), tránh lỗi import "chạy được trên máy mình nhưng hỏng khi đóng gói".

```text
study-assistant/
├── README.md                     # Giới thiệu, cài đặt, chạy, test (cập nhật mỗi mốc)
├── CHANGELOG.md                  # Nhật ký thay đổi theo mốc
├── LICENSE                       # Chọn sau khi quyết định R08 (AGPL nếu giữ PyMuPDF)
├── pyproject.toml                # Metadata gói, cấu hình ruff và pytest (markers)
├── .gitignore                    # Bỏ qua models/, data/, eval/private/, build/, dist/
├── requirements/
│   ├── base.txt                  # Thư viện lõi đã ghim phiên bản
│   ├── gpu-cuda.txt              # llama-cpp-python bản cu125
│   ├── gpu-vulkan.txt            # llama-cpp-python bản vulkan
│   ├── cpu.txt                   # llama-cpp-python bản CPU (dự phòng)
│   ├── dev.txt                   # pytest, pytest-qt, ruff, pyinstaller
│   └── train.txt                 # datasets, accelerate (cho Colab/Kaggle/máy bạn)
├── docs/
│   ├── 01-phan-tich-yeu-cau.md   # Yêu cầu và phụ thuộc
│   ├── 02-kien-truc.md           # Kiến trúc, luồng dữ liệu, schema, interface
│   ├── 03-cau-truc-repo.md       # Tài liệu này
│   ├── 04-danh-sach-task.md      # Task theo thứ tự phụ thuộc và theo tuần
│   ├── 05-rui-ro.md              # Rủi ro tương thích và cách giảm
│   ├── 06-chien-luoc-train.md    # Chiến lược fine-tune embedding
│   ├── 07-tieu-chi-nghiem-thu.md # Tiêu chí nghiệm thu từng mốc
│   ├── nguon-tham-khao.md        # Model, dataset, thư viện, dự án kèm license
│   └── adr/                      # Ghi quyết định kỹ thuật (mỗi lần đổi công nghệ lõi: 1 file, nêu lý do)
├── src/study_assistant/
│   ├── __main__.py               # Điểm vào: python -m study_assistant
│   ├── app.py                    # Tạo QApplication, nạp cấu hình, mở MainWindow
│   ├── config.py                 # Đọc/ghi cài đặt (app_settings + file cấu hình)
│   ├── paths.py                  # Đường dẫn dữ liệu, model; xử lý khi chạy từ exe (sys._MEIPASS)
│   ├── logging_setup.py          # Log ra file; an toàn khi sys.stderr là None (exe không console)
│   ├── core/
│   │   ├── types.py              # Dataclass dùng chung: Locator, Block, Chunk, Hit, Answer...
│   │   ├── errors.py             # Ngoại lệ có thông báo tiếng Việt cho người dùng
│   │   ├── model_manager.py      # Nạp/giải phóng model, ràng buộc 1 model nặng
│   │   └── resources.py          # Đo RAM (psutil), VRAM (NVML), thông tin máy
│   ├── storage/
│   │   ├── db.py                 # Kết nối SQLite, WAL, foreign keys, chạy migration
│   │   ├── migrations/0001_init.sql  # Tạo bảng và trigger FTS5
│   │   └── repositories.py       # Hàm truy cập dữ liệu theo bảng (notebook, document, chunk, chat)
│   ├── ingest/
│   │   ├── loaders/pdf.py        # PyMuPDF: văn bản theo trang, giữ số trang
│   │   ├── loaders/docx.py       # python-docx: tiêu đề, đoạn, bảng
│   │   ├── loaders/pptx.py       # python-pptx: chữ theo slide, kèm ghi chú
│   │   ├── loaders/text.py       # TXT và Markdown (tiêu đề #)
│   │   ├── normalize.py          # NFC, bỏ header/footer lặp, nối dòng gãy, bỏ gạch nối cuối dòng
│   │   ├── chunker.py            # Chia theo cấu trúc, ~450 token, overlap ~60
│   │   └── service.py            # IngestService: điều phối toàn bộ luồng nạp tài liệu
│   ├── nlp/
│   │   ├── vi_tokenize.py        # Bọc underthesea.word_tokenize, chữ thường, escape cho FTS5
│   │   └── token_counter.py      # Đếm token theo tokenizer embedding và tokenizer Qwen
│   ├── index/
│   │   ├── fts.py                # Chỉ mục BM25 trên FTS5, lọc notebook
│   │   ├── embedder.py           # sentence-transformers, tiền tố query:/passage:
│   │   └── faiss_store.py        # IndexIDMap2(IndexFlatIP), 1 file mỗi notebook × model
│   ├── retrieval/
│   │   ├── fusion.py             # RRF
│   │   ├── reranker.py           # Cross-encoder tuỳ chọn
│   │   ├── context.py            # Dựng ngữ cảnh theo ngân sách token Qwen
│   │   └── pipeline.py           # RAGPipeline.ask()
│   ├── llm/
│   │   ├── engine.py             # Bọc llama-cpp-python: nạp, stream, huỷ, đếm token
│   │   ├── prompts.py            # Prompt hệ thống tiếng Việt, mẫu ChatML không thinking
│   │   └── citations.py          # Tách [k], kiểm tra hợp lệ, quy tắc từ chối
│   ├── study/                    # P2
│   │   ├── quiz.py               # Sinh và chấm quiz
│   │   ├── flashcards.py         # Sinh flashcard
│   │   └── srs.py                # SM-2 (nếu kịp)
│   └── ui/
│       ├── main_window.py        # Bố cục 3 cột: notebook | nguồn | chat
│       ├── workers.py            # IngestWorker, ChatWorker (QThread + signal)
│       ├── widgets/notebook_panel.py
│       ├── widgets/source_panel.py   # Kéo thả, danh sách file, trạng thái
│       ├── widgets/chat_panel.py     # Stream câu trả lời, trích dẫn dạng link
│       ├── widgets/study_panel.py    # P2
│       ├── viewers/pdf_viewer.py     # QPdfView, nhảy trang theo trích dẫn
│       ├── viewers/text_viewer.py    # DOCX/PPTX/MD: tô sáng đoạn được trích
│       ├── dialogs/settings.py
│       └── resources/            # Icon, file .qss
├── eval/
│   ├── benchmark/
│   │   ├── schema.json           # Lược đồ câu hỏi: id, loại, câu hỏi, đáp án mẫu, gold (tài liệu, trang, trích đoạn)
│   │   ├── README.md             # Hướng dẫn viết và gắn nhãn 200 câu
│   │   └── questions.jsonl       # Bộ câu hỏi (nếu chứa nội dung có bản quyền: đặt trong eval/private/, không commit)
│   ├── metrics.py                # Recall@k, MRR, nDCG, độ chính xác trích dẫn
│   ├── run_retrieval.py          # So sánh BM25 / dense / hybrid / hybrid+rerank, các embedding
│   ├── run_generation.py         # Sinh câu trả lời cho 1.7B và 4B, ghi tok/s, RAM, VRAM
│   ├── grading/                  # Bảng chấm tay (CSV) và hướng dẫn chấm
│   └── results/exp_00x/          # Kết quả JSON kèm cấu hình, commit, thông tin máy
├── training/
│   ├── README.md                 # Quy trình, quy tắc dữ liệu, danh sách thí nghiệm
│   ├── configs/exp_001.yaml ...  # Siêu tham số mỗi thí nghiệm
│   ├── data_gen/generate_pairs.py    # Sinh cặp câu hỏi–đoạn CỤC BỘ bằng Qwen
│   ├── data_gen/filter_pairs.py      # Lọc tự động, chống rò rỉ benchmark
│   ├── data_gen/mine_negatives.py    # Khai thác hard negative
│   ├── train_embedding.py        # Script train dùng chung cho máy bạn / Colab / Kaggle
│   ├── notebooks/exp_00x_colab.ipynb # Bản notebook dự phòng
│   └── experiments.md            # Nhật ký thí nghiệm (ngày, máy, thời gian, kết quả)
├── scripts/
│   ├── check_env.py              # Kiểm tra Python, FTS5, driver, VRAM, DLL CUDA/Vulkan
│   ├── download_models.py        # Tải model vào models/, kiểm tra sha256
│   ├── bench_llm.py              # Đo tok/s, VRAM theo n_gpu_layers
│   ├── make_tables.py            # Sinh bảng Markdown cho báo cáo từ eval/results
│   └── build_exe.ps1             # Đóng gói PyInstaller
├── packaging/
│   ├── study_assistant.spec      # Cấu hình PyInstaller (onedir, windowed)
│   └── hooks/hook-llama_cpp.py   # Gom DLL của llama_cpp/lib
├── models/                       # KHÔNG commit. llm/, embedding/, reranker/ + manifest.json
└── tests/
    ├── conftest.py               # Fixture chung: DB tạm, notebook tạm, đường dẫn fixture
    ├── fixtures/
    │   ├── make_fixtures.py      # Sinh PDF/DOCX/PPTX tiếng Việt từ văn bản tự viết (không bản quyền)
    │   ├── vi_sample.pdf         # 3–5 trang, có tiêu đề, danh sách, công thức
    │   ├── vi_sample.docx
    │   ├── vi_sample.pptx
    │   └── mini_benchmark.jsonl  # 10 câu hỏi kèm gold cho test tích hợp
    ├── unit/                     # Không cần model, chạy < 30 giây
    │   ├── test_normalize.py
    │   ├── test_loaders.py
    │   ├── test_chunker.py
    │   ├── test_vi_tokenize.py
    │   ├── test_fts.py
    │   ├── test_faiss_store.py
    │   ├── test_fusion.py
    │   ├── test_context.py
    │   ├── test_citations.py
    │   ├── test_repositories.py
    │   ├── test_model_manager.py
    │   └── test_metrics.py
    ├── integration/              # Cần model thật, đánh dấu @pytest.mark.model
    │   ├── test_ingest_pipeline.py
    │   ├── test_retrieval_e2e.py
    │   └── test_mvp.py           # Cổng MVP: PDF → câu trả lời có số trang đúng
    └── ui/                       # pytest-qt, đánh dấu @pytest.mark.ui
        ├── test_main_window.py
        ├── test_drag_drop.py
        └── test_citation_click.py
```

## Quy ước test

| Marker | Ý nghĩa | Lệnh |
|---|---|---|
| (không) | Unit test, không cần model | `pytest -m "not model and not gpu and not ui"` |
| `ui` | Test giao diện bằng pytest-qt | `pytest -m ui` |
| `model` | Cần model trong `models/` | `pytest -m model` |
| `gpu` | Cần GPU NVIDIA | `pytest -m gpu` |
| `slow` | Chạy > 1 phút | `pytest -m slow` |

Quy tắc:
- Mỗi module trong `src/` có ít nhất một file test tương ứng trước khi được tích hợp.
- Fixture tài liệu do mình tự viết nội dung, không dùng giáo trình có bản quyền, để commit được.
- Test UI kiểm tra hành vi (signal, trạng thái), không kiểm tra pixel.
