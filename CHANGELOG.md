# Nhật ký thay đổi

Định dạng theo [Keep a Changelog](https://keepachangelog.com/vi/1.1.0/). Mỗi mốc ghi: đã thêm/sửa gì, kết quả test thực tế, số đo thực tế, lỗi còn tồn tại.

## [Chưa phát hành]

### 19/12/2026: chốt `Qwen3-4B-Q4_K_M` mặc định (ADR 0004) & đánh giá benchmark 200 câu trên 6 giáo trình thật

1. **Chốt `Qwen3-4B-Q4_K_M.gguf` làm LLM mặc định (`config.py`, `scripts/download_models.py`, `llm/engine.py`, `README.md`, `docs/adr/0004-chuyen-mac-dinh-qwen3-4b.md`).** Thêm cờ `--lite` trong `download_models.py` và giữ `SA_LLM_PATH` để đổi về `Qwen3-1.7B-Q4_K_M` trên máy thuần CPU.
2. **Bộ công cụ & benchmark 200 câu chuẩn M2 (`eval/`, `scripts/validate_benchmark.py`, `scripts/make_tables.py`, `tests/unit/test_metrics.py`).**
   - Cơ cấu `40/40/40/30/20/30` (170 có đáp án + 30 không đáp án: 15 in-domain + 15 out-domain; `vi-vi = 124`, `vi-en = 46`; **236 trích đoạn gold** ánh xạ 100% chunk thật trên 6 tài liệu trong `eval/private/` — không commit).
   - Sinh tự động `eval/results/exp_000/retrieval.json`, `generation_qwen4b_sample24.json`, `tables.md` (không chứa văn bản gốc tài liệu).

Kết quả đo trên Windows 11 / GTX 1650 Max-Q (`19/12/2026`, nhánh `wip/phase6-qwen4b-benchmark200`):
- `scripts/bench_llm.py` (`Qwen3-4B-Q4_K_M`): `ttft_s = 0.461 s`, `decode_tok_s = 30.543 tok/s`, `total_s = 7.926 s`, `rss_loaded_mb = 2,147.8`, `rss_after_close_mb = 80.0`, `peak_rss_mb = 2,495.2 MB`.
- `pytest -m model -s` (mặc định `Qwen3-4B`): **5 passed, 222 deselected in 205.62 s** (`page_correct = 10/10`, `refused_correctly = 3/3`, `wrongly_refused = 0`, `peak_rss_mb = 2,438 MB`, `ingest_seconds_4_pages = 37.05 s`).
- `eval/run_retrieval.py` (170 câu có đáp án, 6 file / 238 chunk, `peak_rss_mb = 1,262 MB`):
  - `bm25_raw`: `Recall@5 = 0.835`, `Hit@5 = 0.888`, `MRR@10 = 0.723`, `nDCG@5 = 0.731`.
  - `dense`: `Recall@5 = 0.788`, `Hit@5 = 0.853`, `MRR@10 = 0.742`, `nDCG@5 = 0.726`.
  - `hybrid_app`: **`Recall@5 = 0.868 [0.821, 0.910]`**, **`Hit@5 = 0.923 [0.882, 0.959]`**, **`MRR@10 = 0.771 [0.718, 0.821]`**, **`nDCG@5 = 0.768 [0.718, 0.813]`** (`vi-vi`: `R@5 = 0.897`, `vi-en`: `R@5 = 0.790`, `multi_doc`: `R@5 = 0.500`).
  - Quét ngưỡng Lớp 1 (200 câu): `answerable` min `0.8239` (p50 `0.88`), `in-domain unanswerable` max `0.8735` (p50 `0.87`), `out-domain` max `0.8382` (p50 `0.81`). Ngưỡng `0.75` chỉ bắt `3.3%` tại Lớp 1; `0.82` (`dense_only`) đạt `out-domain = 73.3%`, `false_refusal = 0.0%`, `balanced_acc = 70.0%`. Giữ `0.75` chờ người dùng chốt.
- `eval/run_generation.py --limit 24` (`Qwen3-4B`): `page_hit = 15/18`, `chunk_hit = 15/18`, `wrongly_refused = 1` (`md_007`), `unanswerable_refused = 6/6` (6/6 bởi Lớp 2 LLM), `invalid_markers = 1` (đã loại), `fallback_citations = 0`, trung vị `TTFT = 3,357 ms`, `total = 6,596 ms`, `peak_rss_mb = 2,728 MB`.

### 19/12/2026: sửa lỗi `PdfPane` báo "Không mở được PDF" khi mở nguồn qua `QBuffer`

1. **Nguyên nhân & sửa (`ui/pdf_pane.py`).** Trong PySide6 `6.12`, overload `QPdfDocument.load(QIODevice)` trả về `None` thay vì `QPdfDocument.Error`, khiến điều kiện `error != QPdfDocument.Error.None_` luôn báo lỗi `"Không mở được PDF"` cho mọi luồng xem nguồn (chat cũ, trích dẫn, Quiz, Flashcard, Học cùng trợ lý). Đổi sang đọc `self._document.error()` cho cả hai nhánh `load(buf)` và `load(path)`.
2. **Tăng cường test (`tests/unit/test_qa_fixes.py`).** Kiểm tra `self._document.error() == QPdfDocument.Error.None_`, `not pane._view.isHidden()`, `pane._note.isHidden()` trong `test_bug12_pdf_pane_cleans_old_temp_dir`.

Kết quả đo trên Windows 11 (`19/12/2026`, nhánh `wip/phase5-qa-fixes`):
- Kiểm chứng trực tiếp `Tutorial 1 (UI).pdf` (tr.5–6): `error = Error.None_`, `pages = 20`, `view_hidden = False`, `note_hidden = True`, `current_page_1based = 5`.
- `pytest tests/unit/test_qa_fixes.py tests/ui/ -q`: **56 passed in 32.24 s**; `ruff check src tests scripts`: sạch.

### 19/12/2026: khắc phục 12 phát hiện QA inside-out (`BUG-01..BUG-12` & `CL6` mục lục)

1. **Độ tin cậy nguồn & tóm tắt (`ui/workers.py`, `storage/db.py`, `study/brief.py`, `retrieval/pipeline.py`).**
   - `BUG-01`: `AskWorker._retrieve` truyền `document_ids=[document_id]` để `Học cùng trợ lý` không kéo chunk của tài liệu khác trong cùng notebook.
   - `BUG-02` & `BUG-11`: Nâng cấp `document_briefs` sang khóa chính `(document_id, lang)` (tự migration dữ liệu cũ sang `lang='vi'`), kiểm tra `matches_language` cho cả `summary` lẫn `questions`; `AskWorker._summarize` truyền `cancel=self._cancel` và đưa `models.hold()` vào từng lần gọi `generate`.
   - `CL6`: `_overview_sources` ưu tiên gom danh sách tiêu đề mục (`is_heading`, bỏ trùng và bỏ `[breadcrumb]`, tối đa 40 mục chia đều vào 5 nguồn giữ `chunk_id` thật) thay vì chỉ lấy 5 chunk rải đều ngẫu nhiên.
2. **Quiz/Flashcard & xem trích dẫn (`study/quiz.py`, `ui/study_pane.py`, `ui/main_window.py`, `ui/pdf_pane.py`).**
   - `BUG-04`: Gắn `chunk_id` vào từng câu quiz/thẻ, thêm nút `Xem nguồn` mở đúng trang trên `PdfPane`, thêm 3 nút chấm SM-2 (`Quên` / `Khó` / `Nhớ`) ngay dưới mặt sau thẻ (dùng chung bảng `srs_items` với `Học cùng trợ lý`).
   - `BUG-07` & `BUG-08`: Chuẩn hóa khoảng trắng của `chunk` trong `quiz.grounded`; mở rộng `_CHOICE_LETTER_NOTE` và không trả nguyên câu chứa chữ cái đáp án bị loại trong `clean_explanation`.
   - `BUG-12`: `PdfPane` đọc bản sao PDF highlight vào RAM qua `QBuffer` và xóa ngay thư mục tạm `sa-pdf-*` (tránh khóa file trên Windows và rò `%TEMP%`), dọn thêm trong `closeEvent`.
3. **Nạp tài liệu Office, CLI, GPU fallback & README (`ingest/loaders/docx.py`, `pptx.py`, `cli.py`, `llm/gpu_plan.py`, `README.md`).**
   - `BUG-05` & `BUG-06`: Chuẩn hóa NFC (`normalize_text`) cho DOCX/PPTX; đọc thêm bảng (`tables`) ở DOCX và bảng + group shape + speaker notes ở PPTX.
   - `BUG-09` & `BUG-10`: `cli.py ask` báo lỗi nếu notebook không tồn tại (thay vì tự tạo notebook ma); bật UTF-8 cho `sys.stderr` và bắt gọn `ValueError`/`FileNotFoundError` ở `add`.
   - `BUG-11`: `resolve_runtime_plan` bỏ qua `probe_vulkan_log()` khi `SA_VK_DEVICE=cpu`.
   - `BUG-12`: Sửa `README.md` (`PDF, DOCX, PPTX`, chunk `300/50`, `SA_LLM_PATH`).

Kết quả đo trên Windows 11 / GTX 1650 Max-Q (`19/12/2026`, nhánh `wip/phase5-qa-fixes`):
- `pytest tests/unit/test_qa_fixes.py -q`: **10 passed in 6.12 s**.
- `pytest -m "not model" -q`: **218 passed, 5 deselected in 33.88 s**; `ruff check src tests scripts`: sạch.
- `pytest -m model -s`: **5 passed, 218 deselected in 64.59 s** (`ingest_seconds_4_pages = 10.87`, `chunks = 6`, `page_correct = 10/10`, `refused_correctly = 3/3`, `wrongly_refused = 0`, `peak_rss_mb = 2253`).
- Benchmark đối chứng `Qwen3-1.7B-Q4_K_M` (`1,107.4 MB`) vs `Qwen3-4B-Q4_K_M` (`2,497.3 MB`) qua `SA_LLM_PATH` trên `CL1–CL8` (`Tutorial 1 (UI).pdf`): cả hai chạy full GPU Vulkan (`fell_back_to_cpu = False`); `1.7B` đạt `load = 6.12 s`, `peak_rss_mb = 2,429`, `total_ms` trung vị ~`4.9 s`; `4B` đạt `load = 8.01 s`, `peak_rss_mb = 3,010`, `total_ms` trung vị ~`8.1 s`. `4B` thắng rõ ở `CL7` (hết bịa nút UI & trích đúng `p.9–10`), `CL6` (dọn sạch tiêu đề lặp), `CL3` (mượt hơn), `CL4` (trích gọn `[2]`); nhưng `1.7B` thắng ở `CL1` (đủ bước `Work Weeks` hơn) và `CL5` (`4B` dịch nhầm `Friday` → `Thứ Năm`). Giữ `1.7B` làm mặc định và dùng `SA_LLM_PATH` cho `4B`.

### 19/12/2026: sửa nhiễu BM25 chéo ngôn ngữ Việt–Anh, tách tiêu đề PDF fake-bold và siết prompt chống gộp mục

1. **Tách tiêu đề PDF in đậm giả & giữ nhãn mục cho chunk (`ingest/loaders/pdf.py`, `ingest/chunker.py`).** Nâng cấp `clean_pdf_line` rút gọn cụm lặp tối đa 24 từ; thêm `extract_block_paragraphs` tách riêng dòng tiêu đề lặp hoặc bị vỡ 3 dòng khỏi đoạn thân; siết nhánh đánh số `HEADING_RE` không nhận nhầm số lượng (`"45 minutes"`, `"8 hours"`), nhận diện `Method ...` và tiêu đề Title Case ngắn, đồng thời gắn nhãn `[Mục]` cho chunk tiếp diễn trong giới hạn token. Nạp lại `Tutorial 1 (UI).pdf` (20 trang) ra **31 chunk** tách rõ từng bước `Step 1..6`.
2. **Chống nhiễu BM25 chéo ngôn ngữ & Weighted RRF (`nlp/vi_tokenize.py`, `index/fts.py`, `retrieval/fusion.py`, `retrieval/pipeline.py`).** Tách token thuần ASCII chứa `_` trong `segment()` (tránh `underthesea` ghép nhầm kiểu `click_for_calendar`); thêm `fts.contextual_search` giảm/tắt nhiễu từ nền tràn lan khi hỏi tiếng Việt trên tài liệu không có chữ Việt mà vẫn giữ thuật ngữ chuyên biệt hiếm; hỗ trợ `weights` trong `rrf()` và bảo toàn neo ngữ nghĩa #1 của vector (`dense_hits[0]`); tăng `TOP_K_EACH = 15`.
3. **Siết grounding & mở cấu hình đường dẫn LLM (`llm/prompts.py`, `config.py`).** Hạ `TEMPERATURE = 0.2`, mở `SA_LLM_PATH` trong `config.py`, và cập nhật `SYSTEM_PROMPT` yêu cầu đọc hết mọi `[Nguồn k]` nhưng chỉ lấy thông tin từ nguồn đúng tính năng đang hỏi, giữ nguyên điều khiển UI và không suy diễn/gộp mục khác.

Kết quả đo trên Windows 11 / GTX 1650 Max-Q (`19/12/2026`, nhánh `wip/phase4-rag-grounding`):
- `pytest -m "not model" -q`: **208 passed, 5 deselected in 36.98 s**; `ruff check src tests scripts`: sạch.
- `pytest -m model -s`: **5 passed, 208 deselected in 63.80 s** (`ingest_seconds_4_pages = 11.13`, `chunks = 6`, `page_correct = 10/10`, `refused_correctly = 3/3`, `wrongly_refused = 0`, `peak_rss_mb = 2205`).
- Kiểm chứng trực tiếp trên `Tutorial 1 (UI).pdf` với `Qwen3-1.7B-Q4_K_M`: câu hỏi đổi giờ làm việc nhân lực trích đúng trang 6 và quy trình `"For Calendar"` → `"Work Weeks"` (không còn gộp `Properties` hay `Options`/`8 hours`); câu hỏi phạm vi & ngoại lệ lịch tài nguyên không còn bị từ chối và trả lời đúng `work resources` vs `material/cost` kèm trích dẫn trang 5.

### 18/12/2026: chuẩn bị đóng gói PyInstaller `onedir` (model để ngoài `.exe`)

1. **Hỗ trợ đường dẫn khi đóng gói (`config.py`).** Thêm `app_root()`: khi `sys.frozen == True`, `PROJECT_ROOT` tự trỏ về thư mục chứa `StudyAssistant.exe` để tìm `models/` và ghi `data/` ngay cạnh file chạy.
2. **Cấu hình & script đóng gói (`packaging/study_assistant.spec`, `scripts/build_exe.py`, `docs/15-dong-goi.md`).** Tạo spec `onedir` (gom `0001_init.sql`, `ui/icons/`, thư viện động `llama_cpp`, `faiss`, `underthesea`, `pymupdf`; không đóng gói `models/`), script `build_exe.py` và hướng dẫn kiểm tra.

Kết quả đo trên Windows 11 (`18/12/2026`, nhánh `wip/phase3-notebooklm`):
- `pytest tests/unit/test_packaging.py -q`: **3 passed in 0.05 s**.
- `pytest -m "not model" -q`: **203 passed, 5 deselected in 37.19 s**; `ruff check src tests scripts`: sạch.

### 18/12/2026: checkbox chọn nguồn tài liệu, hỏi nối tiếp nhiều lượt và xác minh model thật trên GPU

1. **Xác minh model thật trên Windows 11 / GTX 1650 Max-Q (`pytest -m model -s`, nhánh `wip/phase3-notebooklm`).**
   - Kết quả thật trên `VuNguyenHa` (`18/12/2026`): **5 passed, 197 deselected in 92.88 s** (`ingest_seconds_4_pages = 34.72`, `chunks = 4`, `page_correct = 10/10`, `refused_correctly = 3/3`, `wrongly_refused = 0`, `peak_rss_mb = 1939`).
2. **Checkbox chọn nguồn tài liệu ở thanh bên (`ui/main_window.py`, `ui/wrapping.py`, `ui/workers.py`, `index/fts.py`, `index/faiss_store.py`, `retrieval/pipeline.py`).** Mỗi tài liệu có ô tick chọn/bỏ chọn (`ItemIsUserCheckable`), phát `selected_sources_changed` xuống `AskWorker.set_document_ids`; `RAGPipeline.retrieve` và `_overview_sources` chỉ tìm trong các tài liệu đang tick; bỏ tick hết thì báo nhắc chọn nguồn.
3. **Hội thoại nhiều lượt cho câu hỏi nối tiếp (`retrieval/pipeline.py`, `llm/prompts.py`).** Lưu tối đa 2 cặp hỏi–đáp hợp lệ gần nhất (`MAX_HISTORY_TURNS = 2`), nhận biết câu nối tiếp (`is_followup_question`) để ghép ngữ cảnh vào truy vấn truy hồi và trừ ngân sách token lịch sử khỏi `CONTEXT_BUDGET` để không vượt `N_CTX = 4096`.

Kết quả đo trên Windows 11 (`18/12/2026`, nhánh `wip/phase3-notebooklm`):
- `pytest -m "not model" -q`: **200 passed, 5 deselected in 40.31 s** (gồm `test_scale.py` 1.25 và 1.5 không `clipped`); `ruff check src tests scripts`: sạch.

### 18/12/2026: gắn kết 4 pha Học cùng trợ lý và đồng bộ ngôn ngữ đầu ra

1. **Đảo thứ tự `CONCEPT_GBNF` và lọc ngôn ngữ (`tutor/prompts.py`, `ui/workers.py`).** Sinh `name` và `summary` trước `citation` và `prereq` để cụm căn cứ khớp đúng ý chính; hỗ trợ tham số `lang` (`"vi"` / `"source"`) đồng bộ với `AskWorker` và lọc `matches_language` khi ở chế độ tiếng Việt.
2. **Gắn chặt Đo → Kế hoạch → Dạy (`tutor/machine.py`).** Pha Đo truyền rõ `name — summary. Căn cứ: citation` vào `_question`; pha Dạy rút gọn ngữ cảnh còn tối đa 2 đoạn (ưu tiên đoạn gốc của ý) và soạn câu kiểm tra hiểu bám đúng lời giảng.
3. **Khóa phạm vi pha Luyện (`tutor/machine.py`).** Khi người học chọn ý trong Kế hoạch (`selected_ids` không rỗng), pha Luyện ưu tiên sinh câu cho các ý yếu của buổi học trước rồi mới bổ sung SRS thuộc đúng các ý đã chọn (không để quiz/thẻ cũ hoặc mục lạc `concept_id=None` từ tab khác đẩy ý vừa học ra ngoài); khi bỏ trống kế hoạch (`confirm_plan([])`) giữ nguyên chế độ ôn bài cũ.

Kết quả đo trên Windows 11 (`18/12/2026`, nhánh `wip/phase2-quality`):
- `pytest tests/unit/test_tutor.py tests/unit/test_tutor_c3.py -q`: **46 passed in 0.69 s**.
- `pytest -m "not model" -q`: **197 passed, 5 deselected in 38.29 s**; `ruff check src tests scripts`: sạch.

### 18/12/2026: bộ chọn ngôn ngữ chung, chống trôi ngôn ngữ Quiz/Flashcard và sửa giải thích đáp án

1. **Bộ chọn ngôn ngữ đầu ra dùng chung (`ui/main_window.py`, `ui/workers.py`, `study/brief.py`, `study/quiz.py`).** Thêm hộp chọn `lang_box` ở thanh bên (`Tiếng Việt` / `Ngôn ngữ gốc tài liệu`, lưu trong `QSettings`) truyền qua `AskWorker.set_language` xuống Tóm tắt, Quiz và Flashcard.
2. **Chống trôi Anh–Việt ở Quiz & Flashcard (`study/quiz.py`).** Đưa `citation` xuống cuối `QUIZ_GBNF` và `CARD_GBNF` để câu trích tiếng Anh không kéo model viết câu hỏi/mặt thẻ sang tiếng Anh; thêm `matches_language(..., lang="vi")` loại mục bị trôi hoàn toàn sang tiếng Anh ở chế độ tiếng Việt (và cho phép ở chế độ `source`).
3. **Sửa lệch chữ cái đáp án trong giải thích (`study/quiz.py`).** Thêm `clean_explanation` xóa cụm như `"Do đó, đáp án đúng là B."` vì `shuffle_choices` xáo thứ tự lựa chọn; dặn trong prompt không nhắc chữ cái A/B/C/D.

Kết quả đo trên Windows 11 (`18/12/2026`, nhánh `wip/phase2-quality`):
- `pytest -m "not model" -q`: **194 passed, 5 deselected in 39.15 s** (gồm `test_scale.py` 1.25 và 1.5 không `clipped`); `ruff check src tests scripts`: sạch.

### 18/12/2026: làm sạch tiêu đề PDF, chunk tiếng Anh, cổng bằng chứng kép và hỏi tổng quan

1. **Làm sạch tiêu đề PDF lặp (`ingest/loaders/pdf.py`).** Thêm `clean_pdf_line` rút gọn tiêu đề lặp do font in đậm giả (ví dụ `"Part Part 1: 1: MS Project UI MS Project UI"` → `"Part 1: MS Project UI"`) và loại dòng trùng liền kề.
2. **Chia đoạn tài liệu tiếng Anh gọn hơn (`ingest/chunker.py`, `config.py`).** Mở rộng `HEADING_RE` nhận `chapter`, `part`, `section`, `step`, `unit`, `module`, `lesson`, `topic`; hạ `MIN_SECTION_TOKENS = 60`, `CHUNK_TOKENS = 300`, `CHUNK_OVERLAP = 50`.
3. **Cổng bằng chứng kép & câu hỏi tổng quan (`retrieval/pipeline.py`, `config.py`, `llm/prompts.py`).** Hạ `MIN_DENSE_SCORE = 0.75`, thêm `MIN_DENSE_WITH_BM25 = 0.68` + `MIN_BM25_SCORE = 1.5` để không từ chối oan khi có từ khóa rõ; thêm `is_overview_question` + `_overview_sources` lấy đoạn rải đều notebook cho câu hỏi tổng quan/mục lục; hạ `PRESENCE_PENALTY = 0.4` và dặn `SYSTEM_PROMPT` giữ nguyên tên nút/menu trong nguồn.

Kết quả đo trên Windows 11 (`18/12/2026`, nhánh `wip/phase2-quality`):
- `pytest -m "not model" -q`: **190 passed, 5 deselected in 42.95 s**; `ruff check src tests scripts`: sạch.

### 18/12/2026: sửa trích dẫn sống, panel Nguồn và tô vàng PDF theo khoảng trang

1. **Sửa lỗi nuốt click chuột ở `WrappingList` (`ui/wrapping.py`).** Bỏ `TextSelectableByMouse` trên `QLabel` con và bật `WA_TransparentForMouseEvents` để click chuột vào bất kỳ chỗ nào trên dòng nguồn/tài liệu đi thẳng tới `QListWidget`; thêm `showEvent` để căn lại kích thước dòng khi panel hiện ra.
2. **Trích dẫn bấm được ngay trong khung chat (`ui/chat_view.py`, `ui/main_window.py`).** Tắt tự điều hướng của `QTextBrowser` (`setOpenLinks(False)`), biến `[1]`, `[1, 2]` trong câu trả lời thành liên kết `cite:k` phát signal `citation_clicked(int)`. Bấm `[k]` trong chat tự mở panel Nguồn, chọn nguồn tương ứng (hoặc tra ngược lịch sử DB nếu là lượt chat cũ) và nhảy tới đúng trang PDF. Panel Nguồn hiển thị số `[k]` ở đầu mỗi mục và con trỏ bàn tay.
3. **Tô vàng PDF đúng trang trong khoảng `page_start..page_end` (`ui/highlight.py`, `ui/pdf_pane.py`).** Thêm `highlight_copy_range` quét cả khoảng trang của đoạn (ưu tiên cụm dài rồi đến cửa sổ 6 từ) và nhảy tới đúng trang khớp thay vì kẹt ở `page_start`.
4. **Nguồn dự phòng khi LLM quên ghi `[k]` (`retrieval/pipeline.py`).** Nếu câu trả lời không bị từ chối nhưng thiếu `[k]`, giữ tối đa 3 nguồn đã truy hồi đưa ra panel Nguồn (`stats["fallback_citations"] = True`) kèm cảnh báo cũ; tăng `quote` lưu DB từ 240 lên 400 ký tự.

Kết quả đo trên Windows 11 (`18/12/2026`, nhánh `wip/phase1-fixes`):
- `pytest tests/ui/test_chat_view.py tests/ui/test_main_window.py tests/unit/test_highlight.py tests/unit/test_citations.py -q`: **24 passed in 10.27 s**.
- `pytest -m "not model" -q`: **186 passed, 5 deselected in 37.06 s**; `ruff check .`: sạch.

### 18/12/2026: sửa trang Tóm tắt (hết lỗi chữ mẫu, thêm GBNF và nút viết lại)

1. **Chống chép chữ mẫu & ép cấu trúc JSON (`study/brief.py`).** Thêm ngữ pháp `BRIEF_GBNF`, bỏ ví dụ giả `"2 đến 4 câu tiếng Việt"` khỏi prompt, lấy tối đa 6 đoạn rải đều toàn tài liệu (`spread_order`) thay vì 6 đoạn đầu.
2. **Lọc placeholder & tự tạo lại bản cache hỏng.** Thêm `is_placeholder_summary`, `is_placeholder_question`, `clean_question` (bỏ tiền tố `"Câu hỏi 1:"`), và `is_valid_brief`. `summarize_document(..., force=False)` tự bỏ qua bản cache chứa chữ mẫu (như `"2 đến 4 câu tiếng Việt"`), đồng thời hỗ trợ `force=True` để viết lại.
3. **Nút "Viết lại tóm tắt" trên giao diện (`ui/main_window.py`, `ui/workers.py`).** Thêm slot `AskWorker.resummarize` (`max_tokens=500`, truyền `grammar=BRIEF_GBNF`), nút `summary_refresh_btn` cùng hàng tiêu đề tóm tắt, và bỏ qua cache lỗi khi chọn tài liệu.

Kết quả đo trên Windows 11 (`18/12/2026`, nhánh `wip/phase1-fixes`):
- `pytest tests/unit/test_brief.py tests/ui/test_redesign.py -q`: **25 passed in 28.05 s**.
- `pytest -m "not model" -q`: **181 passed, 5 deselected in 37.79 s** (gồm `test_scale.py` 1.25 và 1.5 không `clipped`); `ruff check .`: sạch.

### 18/12/2026: sửa lỗi console Windows cp1252 và font offscreen

1. **In UTF-8 trên console Windows (`cp1252`).** Đặt `reconfigure(encoding="utf-8", errors="replace")` cho `sys.stdout` và `sys.stderr` trong 7 script (`scripts/ui_scale_shots.py`, `scripts/tutor_shots.py`, `scripts/tutor_c3_shots.py`, `scripts/tutor_c3_ui_shots.py`, `scripts/bench_tutor.py`, `scripts/bench_study.py`, `scripts/ui_smoke.py`). Cập nhật `tests/ui/test_scale.py` ép `"PYTHONIOENCODING": "cp1252"` để luôn kiểm tra trường hợp này và đọc output bằng `encoding="utf-8", errors="replace"`.
2. **Nạp thư mục font Windows khi chạy Qt offscreen.** Plugin `offscreen` trên Windows không tự tìm `C:\Windows\Fonts`, làm Qt rơi về font giả rộng 13 px/ký tự khiến `test_scale.py` báo `clipped` giả ở nút `Xoá tài liệu đã chọn` và mũi tên `QTabBar`. `scripts/ui_scale_shots.py` tự đặt `QT_QPA_FONTDIR` tới thư mục `Fonts` của Windows khi chưa có.

Kết quả đo trên Windows 11 (`18/12/2026`, nhánh `wip/phase1-fixes`):
- `pytest tests/ui/test_scale.py -q`: **4 passed in 18.65 s** (`1.25` và `1.5`, `clipped == []`).
- `pytest -m "not model" -q`: **174 passed, 5 deselected in 38.01 s**; `ruff check .`: sạch.

### 08/12/2026: sửa hạn chế chế độ trợ lý (C3)

Sửa năm hạn chế còn lại của C2, cộng một mục điều tra vì sao bộ test đầy đủ chậm đi. Chi tiết hành vi mới ở `docs/14-hoc-cung-tro-ly.md`.

1. **Nút Hủy.** Hiện cạnh nút Bắt đầu khi trợ lý đang soạn. Đặt cờ dừng của luồng nền; máy trạng thái kiểm giữa hai lần gọi model. `start`, `next`, `confirm_plan` chạy trong `_transaction`: chụp trạng thái trước, bị hủy thì hoàn tác trong bộ nhớ và **không ghi** buổi học đã lưu. Giao diện nhận lại đúng chỗ cũ, kèm "Đã hủy. Buổi học về đúng chỗ trước khi bấm."
2. **Khôi phục buổi học.** Mỗi bước ghi `phase`, `concept_id`, `pending_json`, `state_json` vào `tutor_sessions` (thêm cột bằng `ALTER TABLE`, dòng cũ giữ nguyên). Mở lại app thì nút **Tiếp tục buổi học trước** gọi `Tutor.resume`, không gọi model. Buổi `done`, bản C2 chưa có `state_json`, hoặc ý đã xoá thì không khôi phục và nói rõ lý do.
3. **`srs_items.concept_id`.** `store.link_concepts` chạy mỗi lần `sync_srs` (kể cả gắn bù). Ưu tiên ý của đoạn chứa `citation` (đoạn nhiều ý: trùng từ nhiều nhất, ít nhất một từ); không có thì ý trùng từ nhiều nhất toàn tài liệu, ngưỡng 30% tập từ ngắn hơn; không đạt thì để trống. CSDL cũ không có cột thì thêm cột.
4. **Câu luyện mới cho ý yếu.** Model soạn câu mới (`QUIZ_GBNF`, kiểm căn cứ nguyên văn, khử trùng với câu đã hỏi và câu đã có trong bài). Chỉ khi soạn thất bại mới dùng lại câu cũ đã đảo lựa chọn, và giao diện báo "đã dùng lại câu cũ".
5. **Ô nghĩ thành lời** ở pha Dạy (không bắt buộc, cắt 400 ký tự). Sai thì lần giảng lại đưa cách hiểu và lựa chọn sai vào prompt; vẫn bị loại nếu cụm căn cứ không nằm nguyên văn trong đoạn.
6. **Vì sao bộ test chậm hơn.** Không phải do mã C2/C3 thêm việc nặng vào test thường. Test trợ lý dùng model giả, mỗi ca vài phần mười giây (ví dụ `test_tutor_tab_runs_whole_session` 0,27 s trong lần đo 07/12). Phần chậm là test model thật (`tests/integration/test_mvp.py`), phụ thuộc máy có rảnh CPU hay không:

| Lần đo | Bộ test | Thời gian | Ghi chú |
|---|---|---:|---|
| C1d (CHANGELOG 06/12) | 128 passed | 123,3 s | máy tương đối rảnh |
| C2 vừa xong (`/workspace/sa-logs/full_pytest.log`, 07/12) | 151 passed | 497,86 s | máy bận |
| C3 giữa chừng (`full_durations.log`, 07/12) | 151 passed | 342,54 s | hai test model: `test_mvp_gate` 208,36 s và `test_llm_refuses_by_itself_when_gate_disabled` 96,52 s (cộng 304,88 s) |
| C3 xong (`/workspace/sa-logs/c3_full_pytest.log`, 08/12 00:18 UTC+7) | 179 passed | 190,53 s | máy tương đối rảnh (load lúc bắt đầu 2,42, RAM trống 7,5 GB); hai test model: 116,79 s và 44,92 s (cộng 161,71 s) |

Cùng file `eval/results/mvp_grok-bot-vm-200320283.json` (10 câu hỏi + 3 câu từ chối, cùng đề): lúc công bố (khôi phục từ bản gốc, ingest 6,12 s, tổng `wall_ms` 70 881) so với hai lần pytest lúc máy bận tự ghi đè (C2 merge: ingest 12,71 s, tổng `wall_ms` 315 821; C3 WIP `a10f129`: ingest 16,26 s, tổng `wall_ms` 189 564). Lúc điều tra, load average máy box khoảng 6–7,5 vì tiến trình Java (Besu) và `beam.smp` chiếm CPU. Đêm 07–08/12 load có lúc lên 355; lần chạy `scripts/tutor_c3_shots.py` (model thật) bị kernel giết vì hết RAM (`oom-kill` pid 499780, python, RSS 2 606 MB, lúc 00:07 08/12 UTC+7).

Cách xử lý trong mã: `test_mvp_gate` chỉ ghi `eval/results/mvp_<máy>.json` khi đặt `SA_WRITE_RESULTS=1`. Số đo đã công bố được khôi phục. Không thể "sửa cho nhanh" khi máy box đang bị tiến trình khác chiếm CPU.

Ảnh phần mới (cửa sổ thật, model giả, `scripts/tutor_c3_ui_shots.py`, vì lần model thật bị OOM): `docs/screenshots/tutor-c3-1-nghi-thanh-loi.png` … `tutor-c3-6-giang-lai-nham-cho-sai.png`, số đo `tutor-c3-ui-report.json`. Trong lần đó: nút Hủy hiện lúc đang soạn; sau khi hủy khôi phục đúng trạng thái, thông báo đúng câu trên; sau khi đóng rồi mở lại, nút Tiếp tục hiện và khôi phục đúng chỗ; lời giảng lại có `retry` và `targeted`, mở đầu bằng chữ người học viết. Lần model thật chưa chạy xong trên máy rảnh.

`QT_QPA_PLATFORM=offscreen python -m pytest -q` (gồm test model, Linux CPU, 08/12 00:18–00:24 UTC+7, load average lúc bắt đầu 2,42, RAM trống 7,5 GB): **179 passed in 190,53 s**. Hai test model: `test_mvp_gate` 116,79 s và `test_llm_refuses_by_itself_when_gate_disabled` 44,92 s. `ruff check .` sạch. File `eval/results/mvp_grok-bot-vm-200320283.json` không bị ghi đè (ingest vẫn 6,12 s, tổng `wall_ms` 70 881).

Lỗi còn: hủy không ngắt được lần gọi model đang chạy; bấm Hủy trước khi worker bắt đầu thao tác thì cờ có thể bị xoá; gắn ý cho quiz/thẻ là heuristic, có thể để trống; mỗi câu luyện mới tốn thêm một lần gọi model; ô nghĩ thành lời chỉ dùng cho một lần giảng lại; chưa đo trên Windows/Vulkan.

### 07/12/2026: chế độ "Học cùng trợ lý" (C2)

Tab thứ năm hết là placeholder. Chọn tài liệu, (tùy chọn) gõ mục tiêu, bấm Bắt đầu buổi học: **Đo** (rút tối đa 5 ý, hỏi tối đa 4 câu, có nút Không biết) → **Kế hoạch** (người học tick/bỏ tick ý, ý tiền đề đứng trước, ý đã vững từ 70% bỏ chọn sẵn) → **Dạy** (lời giảng có ví dụ và cụm căn cứ; panel nguồn tự mở đúng trang và tô cụm đó; câu kiểm tra hiểu; sai thì giảng lại một lần) → **Luyện** (câu quiz/thẻ tới hạn SM-2 và câu đã sai về ý còn yếu). Chi tiết: `docs/14-hoc-cung-tro-ly.md`.

- Mã mới: `tutor/srs.py` (SM-2), `tutor/store.py` (bảng `concepts`, `concept_edges`, `mastery`, `srs_items`, `tutor_sessions`; thêm trong `_migrate`, CSDL cũ giữ nguyên), `tutor/prompts.py` (`CONCEPT_GBNF`, `EXPLAIN_GBNF`, bộ đọc có kiểm căn cứ), `tutor/machine.py` (máy trạng thái, không Qt), `ui/tutor_pane.py`, slot `tutor_*` ở `AskWorker`.
- Code quyết định pha, ý tiếp theo, mức nắm vững, lịch ôn; model chỉ viết chữ theo khuôn JSON. Ý tưởng sư phạm học từ LearnHarness (AGPL-3.0), không chép code hay prompt.
- Chọn SM-2 thay Leitner vì mỗi câu có hệ số dễ riêng (lý do đầy đủ ở docs/14).
- Sửa kèm: mở trích dẫn khi file PDF gốc đã mất không còn ném lỗi trong vòng sự kiện Qt; đổi sáng/tối hoặc làm mới danh sách tài liệu không còn xoá buổi học đang dở.
- Lỗi tìm ra khi đo thật và đã sửa: model Qwen3-1.7B viết `"citation": "Nguyên văn: '...'"` và bỏ sót chữ, nên lần đo đầu **cả 4 lời giảng bị loại** (0 lời giảng). Thêm `salvage_citation` (bỏ nhãn; hoặc lấy cụm dài nhất từ 6 từ liền nhau thật sự có trong đoạn). Model còn gán một ý làm tiền đề cho mọi ý: giờ chỉ giữ tiền đề khi đoạn của ý đó nhắc tên nó.

Đo bằng model thật, CPU máy Linux (Grok Bot), `tests/fixtures/vi_sample.pdf` (4 đoạn), `python scripts/bench_tutor.py`, người học giả (Đo: đúng câu 1, sai các câu sau; Dạy: đúng hết; Luyện: Không biết). Một lần mỗi dòng, không lặp lại:

| Lần | Ý rút được | Câu đo | Lời giảng có căn cứ | Câu kiểm tra | Lần gọi model | Tổng thời gian |
|---|---:|---:|---:|---:|---:|---:|
| Trước khi sửa căn cứ | 4 | 4 | 0 trên 4 ý (đã bỏ qua) | 0 | 21 | 457,7 s |
| Sau khi sửa | 3 | 3 | 3 trên 3 ý | 3 | 17 | 467,9 s |

Hai lần chạy rút ra số ý khác nhau (4 và 3) vì model không tất định. Bước mở đầu (rút ý và soạn câu đo) 140 đến 230 s, mỗi ý ở pha Dạy 40 đến 90 s. Chạy `scripts/tutor_shots.py` (giao diện thật, có mục tiêu) hoàn thành buổi học tới pha kết thúc: 439,8 s model, 4 lời giảng, 3 câu đo; ảnh `docs/screenshots/tutor-*.png`, số đo `tutor-report.json`. Số ở `eval/results/tutor_grok-bot-vm-200320283.json` là của lần 2. Chưa đo trên Windows/Vulkan.

Test: thêm `tests/unit/test_tutor.py` (SM-2, bảng, migration, GBNF biên dịch, máy trạng thái bằng model giả, cứu căn cứ bằng chuỗi model thật đã trả) và `tests/ui/test_tutor_pane.py` (cửa sổ thật, luồng nền thật, model giả chạy trọn buổi học).

### 06/12/2026: quiz và thẻ sinh đủ số, từng đoạn, có ngữ pháp GBNF

Trước đây app đưa 8 đoạn đầu cho model và xin một lúc cả bộ: xin 4 câu quiz thường chỉ giữ được 1 đến 3 câu bám tài liệu. Giờ mỗi lần gọi model chỉ xin một mục từ một đoạn, rải đều khắp tài liệu (`spread_order`). Đầu ra bị ép JSON đúng lược đồ bằng ngữ pháp GBNF (`LlamaGrammar`). Mục trùng, còn chữ mẫu, hoặc citation không nằm trong đúng đoạn thì bị bỏ. Lặp tới khi đủ N, chạm trần `3N+2` lần gọi, hoặc liên tiếp không thêm được mục mới (tài liệu cạn ý). Lần hỏi thứ hai trở đi về cùng một đoạn, prompt chỉ một câu khác trong đoạn. Quiz tự xáo thứ tự lựa chọn và bỏ nhãn "A." đầu lựa chọn.

Đo trên máy Linux CPU (Grok Bot), `tests/fixtures/vi_sample.pdf` (4 đoạn), `python scripts/bench_study.py --n 4 10`, một lần mỗi cặp:

| Loại | Xin | Được | Lần gọi model | Thời gian |
|---|---:|---:|---:|---:|
| quiz | 4 | 4 | 6 | 87,8 s |
| quiz | 10 | 10 | 18 | 333,6 s |
| thẻ | 4 | 4 | 6 | 42,8 s |
| thẻ | 10 | 10 | 24 | 183,6 s |

Số liệu ghi ở `eval/results/study_grok-bot-vm-200320283.json`. Năm lần `ui_smoke.py` (xin 4 câu quiz, 6 thẻ) đều đủ số.

### 06/12/2026: nhật ký sự cố và sửa script smoke thoát im lặng

App ghi `data/logs/crash.log` (đổi chỗ bằng `SA_DATA_DIR`): faulthandler cho crash cấp C, lỗi Python không bắt (luồng chính và luồng nền), cảnh báo Qt (mỗi câu một lần). File quá 1 MB thì chuyển thành `crash.log.1`. Thoát bình thường thì dòng cuối là "Kết thúc bình thường". Chi tiết: `docs/13-nhat-ky-su-co.md`.

`scripts/ui_smoke.py`: luôn đóng cửa sổ khi một bước lỗi (tránh Qt abort vì phá QThread còn chạy, mã 134); khởi động model đi qua signal như app thật; bật faulthandler và crashlog. Năm lần chạy liên tiếp đều mã 0, đủ 8 bước, crash.log ghi nhận thoát bình thường. Năm lần của bản script cũ (trước các sửa này) cũng đều mã 0: lần dừng im lặng trước đó không tái hiện được trên 5+5 lần chạy.

### 06/12/2026: chữ theo tỉ lệ màn hình, màu phụ theme tối

Cỡ chữ đổi sang pt (8,5 / 9 / 10 / 11,5 / 14). Chuỗi font bắt đầu bằng Segoe UI, rồi Noto Sans, Roboto, Helvetica Neue, Arial, DejaVu Sans. `app.configure_high_dpi()` đặt chính sách `PassThrough` trước khi tạo QApplication, để Windows 125% và 150% không bị làm tròn xuống 100% hoặc lên 200%. Kiểm offscreen: `QT_SCALE_FACTOR=1.25` và `1.5`, `scripts/ui_scale_shots.py`, test `tests/ui/test_scale.py`. Cả hai tỉ lệ: dpr đúng, ảnh rộng đúng (1700 và 2040 px cho cửa sổ logic 1360), không nút nào bị cắt chữ.

Dòng phụ dưới tên tài liệu (số trang, trạng thái) lấy màu `muted` của theme đang dùng và vẽ lại khi đổi sáng/tối. Ảnh `docs/screenshots/07-giao-dien-toi.png` xác nhận chữ phụ đọc được trên nền tối.

`python -m pytest -q` (gồm test model, Linux CPU): 128 passed trong 123,3 giây, `ruff check .` sạch.


### 06/12/2026: thiết kế lại giao diện

- Bố cục mới: thanh bên (notebook: chọn, tạo, xoá; tài liệu: thêm, xoá, số trang và trạng thái nạp, thanh tiến độ), năm tab Hỏi đáp, Tóm tắt, Quiz, Flashcard, Học cùng trợ lý, panel Nguồn (trích dẫn và PDF) ẩn/hiện được, thanh trạng thái có model, thiết bị và thời gian câu trả lời cuối.
- Token màu, cỡ chữ, khoảng cách trong `ui/tokens.py`; QSS sáng/tối sinh từ token (`ui/qss.py`); 18 icon SVG Lucide (ISC) tô màu lúc chạy (`ui/icons.py`). Quyết định ghi ở `docs/adr/0003-giao-dien-qss-thuan.md`.
- Mỗi tab có trạng thái trống, đang tải, lỗi (`ui/states.py`). Lỗi hiện tại chỗ thay vì bật hộp thoại.
- Xoá tài liệu dọn SQLite, FTS5 và FAISS; xoá notebook xoá luôn file FAISS của nó. Có hỏi lại trước khi xoá.
- Tab "Học cùng trợ lý" mới có trạng thái trống ghi rõ là đang xây dựng.
- PDF trong panel vừa bề ngang (FitToWidth). Danh sách không còn hai lớp chữ đè nhau.
- Kết quả: `ruff check .` sạch; `python -m pytest -q` (gồm test model, Linux CPU) 103 passed trong 132,4 giây; `scripts/ui_smoke.py` mọi bước OK, ảnh ở `docs/screenshots/`. Lần smoke cuối: nạp 5,8 s; tóm tắt 11,0 s; hỏi đáp token đầu 5,8 s, tổng 8,6 s; quiz 3 câu, 47,7 s; thẻ 5 thẻ, 26,1 s (CPU, máy Grok Bot).

### 06/12/2026: sửa hai lỗi tìm ra khi chụp giao diện

- Tô vàng trích dẫn trước đây không hề hiện trong app: QPdfView (QtPdf) không vẽ annotation của PDF. Giờ bản sao gọi `bake()` để biến highlight thành nội dung trang. Khi cụm 12 từ đầu không khớp vì PDF xuống dòng, app thử các cụm 6 từ trong 48 từ đầu đoạn. Test mới render trang bằng `QPdfDocument` và đếm điểm ảnh vàng.
- Quiz từng ra câu chép nguyên khuôn mẫu trong prompt ("câu hỏi" với bốn lựa chọn "a", "b", "c", "d"). Giờ prompt dùng chỗ trống trong ngoặc nhọn và dặn thay bằng nội dung thật, còn bộ kiểm tra bỏ câu hoặc thẻ còn chữ mẫu, còn ngoặc nhọn, hoặc có hai lựa chọn trùng nhau.

### 06/12/2026: kiểm tra lại đợt 01/12 và script chụp giao diện

Chạy lại trên máy Linux chỉ có CPU (máy của Grok Bot): `python -m pytest -q` (gồm cả test `-m model`) cho 85 passed trong 143,6 giây, `ruff check .` sạch. Không có lỗi phải sửa.

Thêm `scripts/ui_smoke.py`: mở cửa sổ thật ở chế độ không màn hình với model thật, nạp `tests/fixtures/vi_sample.pdf`, đợi tóm tắt, hỏi một câu, bấm trích dẫn, tạo quiz, tạo thẻ, đổi sáng/tối, rồi lưu ảnh vào `docs/screenshots/` và số đo vào `docs/screenshots/smoke-report.json`. Lần chạy đầu: mọi bước OK. Hỏi đáp: token đầu 7,2 s, tổng 8,8 s (CPU). Quiz xin 4 câu nhưng chỉ giữ được 1 câu bám tài liệu (40,0 s). Thẻ: 4 thẻ (29,3 s).

### 01/12/2026: giao diện sáng hoặc tối

Nút "Sáng/Tối" đổi màu nền và chữ. Lựa chọn được nhớ bằng QSettings. Mặc định vẫn là nền sáng.

### 01/12/2026: quiz và flashcard

Tạo quiz bốn lựa chọn hoặc thẻ từ tài liệu đang chọn. Mục không bám chữ trong chunk thì bị loại. Kết quả lưu SQLite. Quiz chấm điểm. Thẻ lật được.

### 01/12/2026: tô đoạn trên bản sao PDF

Bấm trích dẫn PDF vẫn mở đúng trang. Nếu PyMuPDF tìm thấy cụm đầu đoạn, app tô vàng trên file tạm. File gốc không đổi. Không khớp thì chỉ mở trang.

### 01/12/2026: tóm tắt và ba câu gợi ý

Sau khi nạp tài liệu, worker viết tóm tắt và ba câu hỏi, lưu trong `document_briefs`. Lần nạp sau đọc cache. Bấm một câu là hỏi câu đó. JSON hỏng được thử lại một lần.

### 01/12/2026: hiện thời gian câu trả lời

Token vẫn nối dần vào khung chat. Khi xong, dòng `token đầu … · tổng …` hiện dưới câu. Hủy vẫn dừng sinh và không ghi lịch sử.

### 01/12/2026: một khung chat

Câu trả lời chỉ nằm trong khung hội thoại (bong bóng, Markdown). Không còn ô riêng phía dưới. Trích dẫn và PDF vẫn ở dưới khung đó.

### 01/12/2026: nhãn trích dẫn ngắn

Danh sách hiện `tên-file · trang N`, `slide N`, hoặc mục/đoạn DOCX. Không còn tiêu đề dài và chữ "document". Mã chunk chỉ trong tooltip.

### 01/12/2026: chữ trong danh sách xuống dòng

Lịch sử, trích dẫn, danh sách tài liệu và ô câu trả lời không còn thanh cuộn ngang. Test UI `test_text_areas_wrap` trên Linux offscreen.

### 01/12/2026: Vulkan là bản GPU mặc định, đo trên Windows 11 của Vũ Hà

Máy: `VuNguyenHa`, Windows 11, i5-11400H, GTX 1650 Max-Q 4 GB, RAM 8 GB, llama-cpp-python 0.3.36. File gốc để nguyên trong `eval/results/`.

| Bản | Trung vị thời gian câu (10 câu có đáp án) | Trung vị tới token đầu | RAM đỉnh | Trang | Từ chối |
|---|---|---|---|---|---|
| CPU | 15,1 giây (`wall_ms` trung vị 15088,5) | 10,2 giây | 2167 MB | 10/10 | 3/3 |
| Vulkan | 2,2 giây (`wall_ms` trung vị 2163,5) | 1,26 giây | 1524 MB | 10/10 | 3/3 |

Câu Vulkan đầu (`q01`): `total_ms` 11172 (khoảng 11,2 giây sinh chữ, gồm khởi động), `wall_ms` 21794 vì còn nạp model. Các câu sau từ 1,2 đến 5,6 giây. ggml-vulkan thấy 2 thiết bị: 0 = Intel UHD (`uma: 1`), 1 = NVIDIA GTX 1650 Max-Q (`uma: 0`).

#### Quyết định
- Bản GPU mặc định là **Vulkan**. Bản CUDA bỏ: wheel không kèm DLL CUDA nên thiếu `cudart`/`cublas` là không nạp được cả thư viện, trong khi Vulkan đã nhanh hơn CPU khoảng 7 lần trên chính máy này.
- App đặt `GGML_VK_VISIBLE_DEVICES` bằng chỉ số GPU rời trước `llama_backend_init()`. `main_gpu` không dùng vì split theo layer thì llama.cpp bỏ qua tham số đó. Ép card bằng `SA_VK_DEVICE` (số hoặc `cpu`).
- Hết Vulkan hoặc nạp GPU lỗi thì `n_gpu_layers=0`, app vẫn chạy CPU.
- Mở cửa sổ thì luồng hỏi sinh 1 token ngầm, qua `ModelManager`, để câu đầu không trả tiền khởi động.

### 01/12/2026: các mục P0 còn lại, trên đúng mã MVP

Mã gốc trong zip là nguồn. Các mục dưới đây gắn lên layout `src/study_assistant`, không viết lại pipeline.

#### Đã thêm
- Bấm trích dẫn PDF mở đúng trang trong `QPdfView` (`ui/pdf_pane.py`). DOCX/PPTX hiện nhãn và đoạn chữ, vì `QPdfView` không mở được hai định dạng đó.
- Bảng `messages`: lịch sử hỏi đáp theo notebook, hiện lại khi chọn sổ.
- Loader `ingest/loaders/docx.py` (heading + số đoạn) và `pptx.py` (số slide), đi qua `load_document`.
- `IngestWorker` và `AskWorker` trên hai QThread, nút Hủy. `ModelManager.hold()` và khóa file FAISS để llama.cpp không bị gọi từ hai luồng cùng lúc. e5-small vẫn là model nhẹ.
- `scripts/bench_llm.py`. `scripts/check_env.py` in thêm driver và VRAM trống khi có `nvidia-smi`.

#### Đã sửa
- `page_start`: phần gối 60 token đứng đầu đoạn sau. Trước đây `min()` trên cả đoạn kéo `page_start` về trang của phần gối. Giờ lấy trang của các mẩu sau phần gối.

#### Kết quả test trên máy này
Máy: hostname `cursor`, `Linux-6.12.113+-x86_64-with-glibc2.39`, Python 3.12.3, llama-cpp-python 0.3.36 bản CPU. Không có `nvidia-smi`.

- `pytest` (gồm test model): **50 passed in 146.37s**. Trong đó cổng MVP: **10/10** trích đúng trang, **3/3** từ chối. Nạp PDF mẫu 4 trang: 4,9 giây. `peak_rss_mb` của lần chạy cổng đó: 3858 (cùng tiến trình với e5, torch và Qwen). File: `eval/results/mvp_cursor.json`.
- `pytest -m model`: **5 passed in 145.05s**.

#### Số đo `scripts/bench_llm.py` (cùng máy, một lượt sinh, prompt 60 token)
File: `eval/results/bench_cursor.json`.

- Thời gian tới token đầu: 0,414 giây.
- Tốc độ giải mã: 11,02 token/giây, tính bằng `(answer_tokens - 1) / (total - ttft)`. Câu dài 128 token, tổng 11,939 giây.
- RSS trước khi nạp model: 14,8 MB. RSS lúc model còn mở: 2373,7 MB. RSS sau `close()`: 123,6 MB. `ru_maxrss` của tiến trình bench: 2317,6 MB.
- VRAM: null, vì không có `nvidia-smi`. Không điền số của GTX 1650.

#### Còn mở
- Chưa chạy trên Windows 11 của Vũ Hà: cài wheel, `QPdfView` với driver GTX 1650, đường dẫn `D:\Tài liệu\...` trên NTFS, llama-cpp bản Vulkan/CUDA, VRAM thật.
- TXT/MD chưa có.
- Hủy cắt được giữa các bước và giữa các token, không cắt được một lần `encode` đang chạy.

### 25/11/2026: MVP (P0) chạy được trên máy box (Linux, CPU)

#### Đã thêm
- Mã nguồn `src/study_assistant/`: đọc PDF theo trang (PyMuPDF), NFC + bỏ header/footer lặp, chia đoạn theo câu/tiêu đề 450/60 token (đếm bằng tokenizer e5), SQLite có tách notebook, FTS5 BM25 với underthesea (`unicode61 remove_diacritics 0 tokenchars '_'`), e5-small CPU (`query:`/`passage:`) + FAISS, RRF (10 + 10 → 5), ngữ cảnh ≤ 2400 token Qwen, Qwen3-1.7B Q4_K_M qua llama-cpp-python với khối `<think>` rỗng, kiểm tra trích dẫn (trang lấy từ metadata), từ chối 2 lớp, `ModelManager` (1 model nặng), giao diện PySide6 tối giản + 1 QThread, CLI `add/ask/list`.
- `scripts/check_env.py`, `scripts/download_models.py`.
- `requirements/` (base, cpu, gpu-cuda, gpu-vulkan, dev) cho Python 3.12.
- Test: 31 unit, 2 UI (pytest-qt, pipeline giả), 5 integration cần model. PDF mẫu tự viết `tests/fixtures/vi_sample.pdf` (4 trang) và `vi_bio.pdf` (1 trang), sinh bằng `tests/fixtures/make_fixtures.py`; 13 câu hỏi trong `mini_benchmark.jsonl` (10 có đáp án, 3 ngoài tài liệu).
- ADR 0001 (Python 3.12), ADR 0002 (được train trên Kaggle/Colab lúc phát triển, đóng R09). Chế độ "Gia sư" giải đề ghi vào hướng mở rộng (F20, P3).
- Mục 10 "Hiện trạng code MVP" trong `docs/02-kien-truc.md`; nguồn ý tưởng trong `docs/nguon-tham-khao.md` mục 4.1.

#### Đã sửa
- Lỗi luồng: nối signal của worker với lambda khiến hàm chạy trên luồng nền và sửa widget từ sai luồng. Đã đổi sang phương thức của cửa sổ (`_on_progress`).
- Repo chính thức `Qwen/Qwen3-1.7B-GGUF` chỉ có bản Q8_0, nên tải Q4_K_M từ `unsloth/Qwen3-1.7B-GGUF`.

#### Kết quả test thực tế (box: Linux, Intel Xeon 8 vCPU, Python 3.12.16, llama-cpp-python 0.3.36 bản CPU)
- `pytest` (tất cả): **38 passed in 119.32s** (lần chạy cuối; lần trước 105.81s).
- Cổng MVP `tests/integration/test_mvp.py` trên PDF mẫu: **10/10** câu trích đúng trang gold, **3/3** câu ngoài tài liệu bị từ chối, 0 câu có đáp án bị từ chối nhầm, 0 trích dẫn bịa, 0 trích dẫn sang notebook khác. File chi tiết: `eval/results/mvp_grok-bot-vm-200320283.json`.
- Từ chối lớp 2 (tắt cổng cosine): LLM tự từ chối 3/3 câu ngoài tài liệu.
- Lưu ý: PDF mẫu nhỏ và dễ; kết quả này **chưa nói lên** chất lượng trên giáo trình thật.

#### Số đo (box CPU, KHÔNG phải máy Vũ Hà)
- Nạp PDF mẫu 4 trang (4 chunk), gồm cả nạp e5: 6,12 giây (lần chạy cuối; lần trước 5,66 giây).
- Hỏi đáp, 10 câu có đáp án (lần chạy cuối): thời gian tới token đầu 0,18–6,22 giây, **trung vị 4,99 giây**; câu trả lời đầy đủ 1,30–8,88 giây, **trung vị 7,10 giây**. Prompt 1.271–1.280 token, câu trả lời 20–67 token. Câu nhanh bất thường (0,18 giây) là do llama.cpp dùng lại bộ nhớ đệm prompt khi ngữ cảnh giống câu trước. Câu đầu tiên còn cộng thêm thời gian nạp LLM.
- Câu bị từ chối ở lớp 1: 27–48 ms (không gọi LLM).
- RAM cao nhất (e5 + torch + Qwen3-1.7B bản CPU, n_ctx 4096), đo bằng `ru_maxrss`: 3.645 MB khi chạy riêng một script; 3.837 MB trong lần chạy `pytest` đầy đủ (cùng tiến trình với các test khác). Riêng e5 + torch sau khi nạp: 1.312 MB. Trên GPU, trọng số LLM nằm ở VRAM nên RAM dự kiến thấp hơn [chưa đo].
- CLI chạy nguội (mở tiến trình, nạp e5 và LLM, trả lời 110 token): khoảng 24 giây.

#### Còn mở
- Chưa chạy trên Windows 11 của Vũ Hà: cài đặt, FTS5, faiss, underthesea, llama-cpp-python CPU/Vulkan/CUDA, đường dẫn có dấu, xung đột OpenMP giữa torch và faiss (R13).
- Chưa đo GPU (M1.7), chưa có `bench_llm.py`.
- Ngưỡng cosine 0,80 mới hiệu chỉnh trên PDF mẫu.
- Chưa có: bấm trích dẫn mở trang (T14), lịch sử chat, nút huỷ, DOCX/PPTX/TXT/MD, kéo thả.

### 19/11/2026
- Bộ tài liệu thiết kế bước 1 (`docs/01`–`07`, `nguon-tham-khao.md`), README.
- Kiểm chứng sơ bộ trên box (Python 3.11): Qwen3-1.7B Q4_K_M chạy bằng llama-cpp-python 0.3.36 (CPU, ctx 4096), KV cache 448 MiB, RSS 2,25 GB; e5-small + torch CPU RSS khoảng 851 MB; FTS5 mặc định bỏ dấu, nên phải dùng `remove_diacritics 0 tokenchars '_'`; underthesea 9.5.0 chạy offline.

## [M0] – dự kiến 25/11/2026
## [M1 – MVP] – dự kiến 2/12/2026
## [M2] – dự kiến 6/12/2026
## [M3] – dự kiến 9/12/2026
## [M4] – dự kiến 12/12/2026
## [M5 – Nộp bài] – dự kiến 15/12/2026
