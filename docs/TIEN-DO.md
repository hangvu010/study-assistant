# Tiến độ

Cập nhật mỗi lần đẩy `main`. Hash điền sau khi commit, trước khi push.

## Đã xong

- A1. Xuống dòng mọi vùng chữ. Commit `4e407bf`.
- A2. Nhãn trích dẫn ngắn. Commit `418701e`.
- A3. Một khung chat Markdown. Commit `a49c292`.
- B1. Token hiện dần, hủy, thời gian dưới câu. Commit `640db13`.
- B2. Tóm tắt và ba câu gợi ý, cache SQLite. Commit `3776ed0`.
- B3. Tô đoạn trích trên bản sao PDF, file gốc không đổi. Commit `02ae3e4`.
- B4. Quiz và flashcard, bỏ mục không bám chunk, lưu SQLite. Commit `971c948`.
- B5. Nút sáng/tối, nhớ trong QSettings. Commit `e7087fe`.

- C0. Kiểm tra lại A1 đến B5 trên máy Linux CPU: 85 passed (gồm test model), ruff sạch. Thêm `scripts/ui_smoke.py` và ảnh trong `docs/screenshots/`. Commit `ddbba9d`.

- C0b. Sửa tô vàng không hiện trong QPdfView (bake) và quiz chép khuôn mẫu prompt. Commit `c33af5a`.
- C1. Thiết kế lại giao diện: token, icon Lucide, QSS sáng/tối, thanh bên, 5 tab, panel nguồn ẩn được, thanh trạng thái, trạng thái trống/đang tải/lỗi, xoá tài liệu/notebook. Commit `66b2fa3`.

- C1b. Sửa quiz/thẻ thiếu mục: sinh từng đoạn, GBNF, rải đều, khử trùng. Đo trên vi_sample.pdf (CPU): quiz 4/4 (87,8 s) và 10/10 (333,6 s); thẻ 4/4 (42,8 s) và 10/10 (183,6 s). Commit `2c61d20`.
- C1c. Nhật ký sự cố `data/logs/crash.log`; sửa `ui_smoke.py` đóng cửa sổ khi lỗi và khởi động model đúng luồng. Smoke mới 5/5. Commit `ea84bd3`.
- C1d. Cỡ chữ pt, font Segoe UI, HiDPI PassThrough, chụp 125%/150%; sửa màu phụ theme tối. Commit `4e6212d`.

- C2. Chế độ "Học cùng trợ lý": Đo → Kế hoạch → Dạy → Luyện, GBNF, bảng ý/mức nắm vững, SM-2 nối `study_sets`, tab giao diện, test model giả (unit + UI), đo model thật (`scripts/bench_tutor.py`, `scripts/tutor_shots.py`). Bộ test đầy đủ lúc merge: 151 passed (497,9 s, máy bận); ruff sạch. Chi tiết `docs/14-hoc-cung-tro-ly.md`. Commit: xem `git log` nhánh `main` (60834ac).

- C3. Sửa hạn chế chế độ trợ lý: nút Hủy hoàn tác và không ghi buổi đã lưu; khôi phục đúng pha/câu khi mở lại app (`state_json`); gắn `concept_id` cho quiz/thẻ (heuristic + migration); câu luyện mới cho ý yếu (GBNF, căn cứ, khử trùng, fallback có báo); ô nghĩ thành lời để giảng lại nhắm chỗ hiểu sai; điều tra bộ test chậm (nguyên nhân: test model thật bị tranh CPU, không phải mã trợ lý). Ảnh `docs/screenshots/tutor-c3-*.png` (cửa sổ thật, model giả; lần model thật bị OOM 08/12 00:07 UTC+7). Bộ test đầy đủ: 179 passed (190,53 s, máy tương đối rảnh, load lúc bắt đầu 2,42); ruff sạch. Chi tiết `docs/14-hoc-cung-tro-ly.md`. Commit: xem `git log` nhánh `main` (b1fd470).

- D1 (Bước 1/Giai đoạn 1, `18/12/2026`, nhánh `wip/phase1-fixes`): Sửa lỗi in UTF-8 trên console Windows (`cp1252`) ở 7 script và nạp `QT_QPA_FONTDIR` khi chạy Qt `offscreen` trên Windows. Bộ test `not model` trên Windows 11: **174 passed, 5 deselected in 38.01 s** (gồm `tests/ui/test_scale.py`: 4 passed); `ruff check .` sạch.
- D2 (Bước 2/Giai đoạn 1, `18/12/2026`, nhánh `wip/phase1-fixes`): Sửa trang Tóm tắt (thêm `BRIEF_GBNF`, bỏ chữ mẫu trong prompt, lọc placeholder + tiền tố `Câu hỏi 1:`, rải đều chunk toàn tài liệu, tự làm mới cache hỏng, thêm nút `Viết lại tóm tắt`). Bộ test `not model` trên Windows 11: **181 passed, 5 deselected in 37.79 s**; `ruff check .` sạch.
- D3 (Bước 3/Giai đoạn 1, `18/12/2026`, nhánh `wip/phase1-fixes`): Sửa trích dẫn sống (`WrappingList` nhận click, liên kết `[k]` trong `ChatView`, đánh số `[k]` ở panel Nguồn, `highlight_copy_range` trên `page_start..page_end`, nguồn dự phòng khi LLM quên `[k]`). Bộ test `not model` trên Windows 11: **186 passed, 5 deselected in 37.06 s**; `ruff check .` sạch.
- D4 (Bước 4/Giai đoạn 2, `18/12/2026`, nhánh `wip/phase2-quality`): Làm sạch tiêu đề PDF lặp (`clean_pdf_line`), hỗ trợ tiêu đề tiếng Anh + giảm chunk (`300`/`50`), cổng bằng chứng kép (BM25 + dense), xử lý câu hỏi tổng quan/mục lục, hạ `PRESENCE_PENALTY = 0.4`. Bộ test `not model` trên Windows 11: **190 passed, 5 deselected in 42.95 s**; `ruff check src tests scripts` sạch.
- D5 (Bước 5/Giai đoạn 2, `18/12/2026`, nhánh `wip/phase2-quality`): Thêm bộ chọn ngôn ngữ chung (`Tiếng Việt` / `Ngôn ngữ gốc tài liệu`), đảo thứ tự `QUIZ_GBNF`/`CARD_GBNF` chống trôi ngôn ngữ, lọc `matches_language`, và xóa chữ cái A/B/C/D trong `clean_explanation`. Bộ test `not model` trên Windows 11: **194 passed, 5 deselected in 39.15 s**; `ruff check src tests scripts` sạch.
- D6 (Bước 6/Giai đoạn 2, `18/12/2026`, nhánh `wip/phase2-quality`): Đảo thứ tự `CONCEPT_GBNF` (`name`, `summary` trước `citation`), gắn kết 4 pha Đo → Kế hoạch → Dạy → Luyện (giới hạn 2 đoạn ở pha Dạy, pha Luyện ưu tiên ý yếu và lọc SRS theo các ý đã chọn trong Kế hoạch), đồng bộ tùy chọn ngôn ngữ cho Trợ lý. Bộ test `not model` trên Windows 11: **197 passed, 5 deselected in 38.29 s**; `ruff check src tests scripts` sạch.
- D7 (Bước 7–8/Giai đoạn 3, `18/12/2026`, nhánh `wip/phase3-notebooklm`): Chạy kiểm chứng model thật trên Windows 11 / GTX 1650 Max-Q (`pytest -m model -s`: **5 passed in 92.88 s**, `page_correct 10/10`, `refused_correctly 3/3`, `wrongly_refused 0`, `peak_rss_mb 1939`). Thêm checkbox chọn nguồn tài liệu và hỏi đáp nối tiếp 2 lượt gần nhất. Bộ test `not model`: **200 passed, 5 deselected in 40.31 s**; `ruff check src tests scripts` sạch.
- D8 (Bước 9/Giai đoạn 3, `18/12/2026`, nhánh `wip/phase3-notebooklm`): Thêm `config.app_root()` hỗ trợ `sys.frozen`, `packaging/study_assistant.spec`, `scripts/build_exe.py`, và `docs/15-dong-goi.md`. Bộ test `not model`: **203 passed, 5 deselected in 37.19 s**; `ruff check src tests scripts` sạch. (Chưa chạy build `.exe` thật vì `.venv` chưa cài `pyinstaller`.)
- D9 (Khắc phục lỗi thực nghiệm trên `Tutorial 1 (UI).pdf`, `19/12/2026`, nhánh `wip/phase4-rag-grounding`): Tách tiêu đề PDF fake-bold (`extract_block_paragraphs`) + nhãn mục chunk + siết `HEADING_RE` tránh bắt nhầm đơn vị thời gian; tách ASCII `_` trong `vi_tokenize.segment`; thêm `fts.contextual_search` lọc nhiễu BM25 chéo ngôn ngữ Việt–Anh + Weighted RRF + neo vector #1; siết `SYSTEM_PROMPT` (`TEMPERATURE = 0.2`) và mở biến môi trường `SA_LLM_PATH`. Bộ test `not model`: **208 passed, 5 deselected in 36.98 s**; `pytest -m model -s`: **5 passed in 63.80 s** (`page_correct 10/10`, `refused_correctly 3/3`, `wrongly_refused 0`, `peak_rss_mb 2205`); `ruff check src tests scripts` sạch. Đã nạp lại `Tutorial 1 (UI).pdf` (31 chunk) trong `data/app.db`.
- D10 (Vá toàn bộ phát hiện QA inside-out Bước A, `19/12/2026`, nhánh `wip/phase5-qa-fixes`): Sửa `BUG-01` (`Tutor` lọc `document_id`), `BUG-02` + `BUG-11` (cache tóm tắt theo `(document_id, lang)` + `matches_language` + `cancel`/nhả `hold`), `CL6` (gom tối đa 40 tiêu đề mục cho overview), `BUG-04` (gắn `chunk_id` + nút `Xem nguồn` Quiz/Flashcard + 3 nút SM-2 `Quên/Khó/Nhớ`), `BUG-05/06` (DOCX/PPTX NFC + bảng/notes), `BUG-07/08` (`quiz.grounded` newline & `clean_explanation`), `BUG-09/10` (CLI), `BUG-11` (bỏ probe Vulkan khi `SA_VK_DEVICE=cpu`), `BUG-12` (`PdfPane` dùng `QBuffer` xóa ngay `sa-pdf-*` + sửa `README.md`). Bộ test `not model`: **218 passed, 5 deselected in 33.88 s**; `pytest -m model -s`: **5 passed in 64.59 s** (`page_correct 10/10`, `refused_correctly 3/3`, `wrongly_refused 0`, `peak_rss_mb 2253`); `ruff check src tests scripts` sạch.
- D11 (Benchmark đối chứng `Qwen3-1.7B` vs `Qwen3-4B` qua `SA_LLM_PATH`, `19/12/2026`, nhánh `wip/phase5-qa-fixes`): `Qwen3-4B-Q4_K_M` (`2,497.3 MB`) nạp full GPU Vulkan (`fell_back_to_cpu = False`, `load = 8.01 s`, `peak_rss_mb = 3,010 MB`). Sửa triệt để lỗi bịa nút/lệch trích dẫn ở `CL7`, sạch hơn ở `CL6`/`CL3`/`CL4`, nhưng dịch sai `Friday` → `Thứ Năm` ở `CL5` và dừng sớm ở `CL1`. Giữ `1.7B` mặc định, `4B` dùng tùy chọn qua `SA_LLM_PATH`.
- D12 (Hotfix `PdfPane` `QBuffer`, `19/12/2026`, nhánh `wip/phase5-qa-fixes`): Sửa lỗi `QPdfDocument.load(QBuffer)` trả `None` làm hiện `"Không mở được PDF"` ở mọi luồng xem nguồn (đổi sang kiểm tra `self._document.error()`). Kiểm chứng `Tutorial 1 (UI).pdf` mở đúng tr.5 (`view_hidden = False`), `pytest tests/unit/test_qa_fixes.py tests/ui/ -q`: **56 passed in 32.24 s**, `ruff check src tests scripts` sạch.
- D13 (`Qwen3-4B` mặc định + Benchmark 200 câu M2, `19/12/2026`, nhánh `wip/phase6-qwen4b-benchmark200`): Chuyển mặc định sang `Qwen3-4B-Q4_K_M.gguf` ([ADR 0004](adr/0004-chuyen-mac-dinh-qwen3-4b.md)), thêm `--lite` trong `download_models.py`. `bench_llm.py`: `30.543 tok/s`, `ttft = 0.461 s`, `peak_rss_mb = 2495.2 MB`. `pytest -m model -s`: **5 passed in 205.62 s** (`page_correct 10/10`, `refused_correctly 3/3`, `wrongly_refused 0`). Xây dựng & xác minh 100% bộ **200 câu** (`40/40/40/30/20/30`, 236 gold, lưu tại `eval/private/` không commit). `eval/run_retrieval.py`: `hybrid_app` đạt **`Recall@5 = 0.868`**, **`Hit@5 = 0.923`**, **`MRR@10 = 0.771`**, **`nDCG@5 = 0.768`**. `eval/run_generation.py --limit 24`: `page_hit = 15/18`, `unanswerable = 6/6` (Lớp 2 cứu 6/6), `peak_rss_mb = 2728 MB`. Sinh bảng tự động tại `eval/results/exp_000/tables.md`.
- D14 (Đánh giá sinh câu trả lời đủ 200 câu, `19/12/2026`, nhánh `wip/phase6-qwen4b-benchmark200`, commit `3b68572`): Chạy đủ 200 câu sinh câu trả lời với `Qwen3-4B-Q4_K_M.gguf` (`MIN_DENSE_SCORE = 0.75`, 28m42s): trích đúng trang **151/170 (88.8%)**, chunk gold **148/170 (87.1%)**, từ chối oan **10/170 (5.9%)**, từ chối đúng **29/30 (96.7% — in-domain 14/15, out-domain 15/15)**, `invalid_markers = 1`, `fallback_citations = 0`, trung vị `TTFT = 3,845 ms` / `total = 6,989 ms`, `Peak RSS = 2,966 MB`. Cập nhật `eval/results/exp_000/generation_qwen4b_full200.json` và `eval/results/exp_000/tables.md`.
- D15 (Sửa lỗi thực tế VT9/VT11/VT12 trên `Chương 6 Thông tin vô tuyến.pdf`, `19/12/2026`, nhánh `wip/phase6-qwen4b-benchmark200`, commit `c30ffa2`): Tách chữ Việt/nhãn cấu trúc dính liền số (`Ví dụ1` → `Ví dụ 1`, giữ nguyên mã ASCII), thu hẹp `_FOLLOWUP_HINTS`, thêm `fts.phrase_search` khớp chính xác cụm nhãn + số, dọn `[k]` thừa trên câu từ chối thuần (`citations._is_pure_refusal`), và cảnh báo trang ảnh/sơ đồ ít chữ khi nạp PDF. Bộ test `not model`: **228 passed, 5 deselected**; `validate_benchmark.py`: 200/200 hợp lệ, 236/236 gold.
- D16 (Đóng gói Windows `PyInstaller onedir`, `19/12/2026`, nhánh `wip/phase6-qwen4b-benchmark200`, commit `02c59ff`): Sửa lỗi chạy frozen (`crashlog` kiểm tra `sys.stderr is not None`, `--probe-vulkan` nội bộ cho `gpu_plan` tránh mở lặp GUI, `--smoke-test`, lọc `underthesea/agent` & `address` trong `packaging/study_assistant.spec`), build thành công bản portable `dist/StudyAssistant/StudyAssistant.exe` (`onedir`, 1.06 GB riêng app / 3.82 GB kèm `Qwen3-4B` + `multilingual-e5-small`). Smoke test offline trên `.exe` đạt 100% (`ok: true`, nhận GPU Vulkan GTX 1650 Max-Q, `embedding_dim = 384`, `MainWindow` mở/đóng sạch). Bộ test `not model`: **230 passed, 5 deselected**; `ruff` sạch.

## Đang làm

- Không có.

## Bước tiếp

- Đo chế độ trợ lý trên Windows/Vulkan của máy học. Các hạn chế còn lại xem docs/14 (hủy không ngắt lần gọi đang chạy; gắn ý heuristic; chưa đo GPU).

## Lỗi đã biết

- Chế độ Học cùng trợ lý (sau C3): mỗi bước có model mất 40 đến 90 s trên CPU box (mở đầu 140 đến 230 s); hủy không ngắt được lần gọi model đang chạy, và bấm Hủy trước khi worker bắt đầu thì cờ có thể bị mất; gắn `concept_id` cho quiz/thẻ là heuristic, có thể để trống; mỗi câu luyện mới tốn thêm một lần gọi model; ô nghĩ thành lời chỉ dùng cho một lần giảng lại; khôi phục chỉ cho buổi chưa xong; model 1.7B đôi khi rút số ý khác nhau giữa hai lần chạy và gán tiền đề sai (đã lọc); chưa đo trên Windows/Vulkan. Danh sách đầy đủ ở docs/14.
- Bộ test đầy đủ chậm đi chủ yếu vì test model thật bị tranh CPU trên máy box dùng chung (123,3 s / 128 test lúc C1d; 497,86 s / 151 test lúc C2 vừa xong). Không phải do test trợ lý (model giả). Pytest thường không còn ghi đè `eval/results` trừ khi `SA_WRITE_RESULTS=1`.
- Quiz và thẻ xin N mục lớn hơn số ý thật trong tài liệu thì có thể ít hơn N (app dừng sớm khi cạn ý, không bịa). Trên vi_sample.pdf (4 đoạn) lần đo này đủ cả N=4 và N=10.
- Lần `ui_smoke.py` dừng im lặng (06/12, trước khi sửa script) không tái hiện được: 5 lần bản cũ và 5 lần bản mới đều mã 0. Nguyên nhân gốc vẫn chưa rõ; lần sau xem `data/logs/crash.log`.
- Giao diện 125%/150% mới kiểm offscreen trên Linux. Font Segoe UI và tỉ lệ màn hình thật trên Windows 11 chưa xem.

- Chưa kiểm xuống dòng trên Windows. Qt trên Linux offscreen đã bật `wordWrap`.
