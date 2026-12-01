# 04. Danh sách task theo thứ tự phụ thuộc

Số giờ là **ước tính**, đã tính thêm thời gian học Python (bạn vừa học vừa làm). Sau tuần 1 mình sẽ so giờ thực tế với ước tính và điều chỉnh. Nếu bị trễ, cắt theo thứ tự: P3 → P2 (flashcard trước, quiz sau) → các thí nghiệm phụ của P1. P0 không cắt.

Tuần: **W1** 19–25/11 · **W2** 26/11–2/12 · **W3** 3–9/12 · **W4** 10–15/12.

Mỗi task chỉ tính là xong khi: có test như cột "Bằng chứng hoàn thành" và test đó chạy xanh, README/CHANGELOG được cập nhật nếu thay đổi cách chạy, và có báo cáo ngắn (file đã sửa, cách chạy, kết quả test thực tế, lỗi còn lại, task tiếp theo).

## Tiến độ thực tế (cập nhật 01/12/2026)

Đã có số đo trên Windows 11 của Vũ Hà (i5-11400H, GTX 1650 Max-Q, 8 GB). Bản GPU dùng Vulkan, không dùng CUDA. "Xanh trên box" vẫn là máy Linux CPU của trợ lý.

| Task | Trạng thái | Ghi chú |
|---|---|---|
| T01 | Một phần | `check_env.py` in cả thiết bị LLM (GPU rời hoặc CPU). Windows đã chạy được app; ảnh chụp `docs/env/` vẫn do Vũ Hà lưu |
| T02 | Xong (box) | `pyproject.toml`, markers, `.gitignore`, `ruff check` sạch |
| T03 | Một phần | Cửa sổ tối giản 2 cột (notebook + tài liệu / hỏi đáp), 1 QThread. Chưa có kéo thả, chưa 3 cột |
| T04 | Một phần | Bảng notebooks, documents, chunks, chunks_fts + trigger. Chưa có bảng chat, models, vector_indexes |
| T05–T07 | Xong (box) | Có test: loader, NFC, header/footer, chunker, FTS5 giữ dấu, ký tự đặc biệt |
| T08 | Một phần | `ingest/service.py` + worker; bỏ qua file trùng; chưa có nút huỷ |
| T09 | Xong (box) | e5-small CPU + FAISS (1 file/notebook); test lưu/nạp, đường dẫn có dấu |
| T10 | Xong phần chọn backend | Vulkan là bản GPU. CUDA bỏ. CPU và Vulkan đều 10/10 trang, 3/3 từ chối trên Windows. Chưa có `pytest -m "model and gpu"` trên card |
| T11–T13 | Xong (box) | RRF, ngữ cảnh theo ngân sách token Qwen, kiểm tra trích dẫn, từ chối 2 lớp |
| T14 | Một phần | Đã bấm trích dẫn mở `QPdfView`, đã có lịch sử chat. Chưa kiểm bấm trang trên Windows |
| T15 | Xanh trên box và trên Windows | CPU và Vulkan của Vũ Hà đều 10/10 trang, 3/3 từ chối. File trong `eval/results/mvp_VuNguyenHa_win11_*.json` |
| T16 | Chưa | |

## Tuần 1 (19–25/11): môi trường, khung app, đọc PDF

| ID | Task | Phụ thuộc | Giờ | Ưu tiên | Bằng chứng hoàn thành (test) |
|---|---|---|---|---|---|
| T01 | Cài Python 3.12 (đổi từ 3.11.9, ADR 0001), venv, `requirements/base.txt`; viết `scripts/check_env.py` (phiên bản Python, FTS5, AVX2, driver NVIDIA, VRAM trống, DLL CUDA/Vulkan, VC++ runtime) | – | 4 | P0 | `python scripts/check_env.py` in toàn bộ OK trên máy bạn; ảnh chụp kết quả lưu vào `docs/env/` |
| T02 | Khung repo: `pyproject.toml`, ruff, pytest, markers, `.gitignore`, README/CHANGELOG | T01 | 2 | P0 | `pytest` chạy 1 test khói (import gói) xanh; `ruff check` sạch |
| T03 | Khung PySide6: cửa sổ 3 cột (notebook, nguồn, chat), thanh trạng thái, vùng kéo thả, lớp worker dùng QThread | T02 | 8 | P0 | `tests/ui/test_main_window.py`: cửa sổ mở, 3 panel tồn tại; `test_drag_drop.py`: thả file giả phát signal kèm đường dẫn; nhịp tim UI không trễ > 200 ms khi worker chạy việc giả 3 giây |
| T04 | SQLite: `db.py`, migration `0001_init.sql` (notebooks, documents, chunks, chunks_fts + trigger, models, vector_indexes, chat), repositories | T02 | 6 | P0 | `test_repositories.py`: CRUD notebook/document; xoá notebook xoá dây chuyền chunks; FTS đồng bộ sau INSERT/DELETE; chunk của notebook A không xuất hiện khi tìm trong notebook B |
| T05 | `normalize.py` + loader PDF (PyMuPDF), giữ số trang, NFC, bỏ header/footer lặp | T02 | 6 | P0 | `test_loaders.py`: `vi_sample.pdf` (3 trang) trả 3 trang đúng số; chuỗi tiếng Việt có dấu khớp sau NFC; trang trắng sinh cảnh báo; `test_normalize.py`: chuỗi NFD → NFC |
| T06 | `token_counter.py` + `chunker.py` (theo tiêu đề/đoạn, 450/60) | T05 | 6 | P0 | `test_chunker.py`: không chunk nào > 512 token kể cả tiền tố "passage: "; overlap 40–80 token; mọi chunk có `page_start`; chạy hai lần cho kết quả giống hệt |
| T07 | `vi_tokenize.py` + `fts.py` (FTS5 `remove_diacritics 0 tokenchars '_'`), tìm BM25 lọc notebook | T04, T06 | 4 | P0 | `test_vi_tokenize.py`, `test_fts.py`: "mà" và "ma" khác nhau; truy vấn "thuật toán sắp xếp" trả đúng chunk ở hạng 1 trên fixture; ký tự `"`, `*`, `(` trong câu hỏi không làm lỗi cú pháp FTS5 |
| T08 | `IngestService` + `IngestWorker`: thả PDF → danh sách trang và chunk hiện trên UI, thanh tiến độ, huỷ | T03, T05–T07 | 5 | P0 | `test_ingest_pipeline.py`: ingest fixture → `status='indexed'`, số chunk > 0; thả trùng file bị bỏ qua; `pytest-qt` kiểm tra signal tiến độ tăng dần |
| | **Cộng W1** | | **41** | | **Mốc M0** |

## Tuần 2 (26/11–2/12): embedding, LLM, trích dẫn → cổng MVP

| ID | Task | Phụ thuộc | Giờ | Ưu tiên | Bằng chứng hoàn thành (test) |
|---|---|---|---|---|---|
| T09 | `download_models.py` (e5-small, Qwen3-1.7B Q4_K_M, sha256) + `embedder.py` + `faiss_store.py`; nối vào ingest | T08 | 5 | P0 | `test_faiss_store.py`: lưu/nạp cho kết quả giống hệt; xoá tài liệu xoá vector; vector chuẩn hoá L2; đo thời gian embedding 100 chunk trên máy bạn và ghi vào CHANGELOG |
| T10 | Cài llama-cpp-python (thử CUDA cu125 và Vulkan), `llm/engine.py`, prompt không thinking, stream, huỷ; `scripts/bench_llm.py` | T01 | 6 | P0 | `pytest -m "model and gpu"`: sinh được tiếng Việt, không có `<think>` có nội dung; log ghi số layer đã đưa lên GPU; bảng tok/s và VRAM của CUDA và Vulkan lưu ở `eval/results/env/` |
| T11 | `fusion.py` (RRF k=60) + truy hồi dense; `retrieval/pipeline.py` lấy top 10 mỗi bên → 5 | T07, T09 | 3 | P0 | `test_fusion.py`: kết quả khớp ví dụ tính tay; `test_retrieval_e2e.py`: trên `mini_benchmark.jsonl`, hybrid không thấp hơn BM25 về Recall@5 (nếu thấp hơn thì ghi lại, không sửa số) |
| T12 | `context.py`: ngân sách 2000–2500 token Qwen, đánh số nguồn, ghi vị trí | T10, T11 | 3 | P0 | `test_context.py`: không bao giờ vượt ngân sách; mỗi nguồn có locator; bỏ chunk hạng thấp trước |
| T13 | `citations.py`: tách `[k]`, loại trích dẫn ngoài danh sách, quy tắc từ chối hai lớp | T12 | 4 | P0 | `test_citations.py`: `[9]` khi chỉ có 5 nguồn bị loại; trang lấy từ metadata; câu hỏi ngoài tài liệu trong fixture → `refused=True` |
| T14 | Chat UI: stream, trích dẫn dạng link, `pdf_viewer.py` (QPdfView) nhảy đúng trang, lưu lịch sử | T03, T13 | 7 | P0 | `test_citation_click.py`: bấm trích dẫn trang 3 → viewer ở trang 3; lịch sử còn sau khi mở lại app |
| T15 | **Cổng MVP**: `tests/integration/test_mvp.py` + kịch bản demo + README hướng dẫn chạy | T09–T14 | 3 | P0 | `test_mvp.py` xanh trên máy bạn: PDF tiếng Việt → hỏi 10 câu trong `mini_benchmark.jsonl` → mỗi câu trả lời có ≥ 1 trích dẫn hợp lệ, số trang được trích chứa đoạn gold. Ghi kết quả thật (ví dụ 8/10) vào CHANGELOG |
| T16 | Lược đồ benchmark + công cụ gắn nhãn; **bạn bắt đầu viết 200 câu** (40 định nghĩa, 40 giải thích, 40 thuật toán/công thức, 30 tổng hợp nhiều đoạn, 20 nhiều tài liệu, 30 không có đáp án) | T09 | 3 + 10 (bạn viết) | P1 | `scripts/validate_benchmark.py`: đủ 200 câu, đúng số lượng mỗi loại, mọi câu có đáp án có ≥ 1 gold ánh xạ được tới chunk tồn tại. Có thể xong trong W3 |
| | **Cộng W2** | | **44** | | **Mốc M1 (MVP)** |

Không bắt đầu T17 trở đi cho tới khi T15 xanh.

## Tuần 3 (3–9/12): định dạng còn lại, đánh giá, fine-tune

| ID | Task | Phụ thuộc | Giờ | Ưu tiên | Bằng chứng hoàn thành (test) |
|---|---|---|---|---|---|
| T17 | Loader DOCX, PPTX, TXT, MD + `text_viewer.py` | T15 | 5 | P0 | `test_loaders.py`: PPTX trả đúng số slide và chữ ghi chú; DOCX trả `heading_path`; trích dẫn hiển thị "slide 4" / "mục 2.3" |
| T18 | `eval/metrics.py` + `run_retrieval.py`: BM25, dense, hybrid, hybrid+rerank; Recall@5, MRR@10, nDCG@5, độ trễ | T15, T16 | 5 | P1 | `test_metrics.py`: khớp ví dụ tính tay; chạy trên 200 câu sinh `eval/results/exp_000/retrieval.json` kèm commit, cấu hình, thông tin máy |
| T19 | `reranker.py` (mmarco-mMiniLMv2) bật/tắt trong cài đặt | T11 | 3 | P1 | Test: trả về hoán vị của đầu vào; độ trễ trung bình trên 200 câu được ghi lại |
| T20 | Sinh cặp câu hỏi–đoạn **cục bộ** bằng Qwen (`generate_pairs.py`), lọc tự động, chống rò rỉ benchmark, duyệt tay mẫu ngẫu nhiên | T10, T16 | 5 + thời gian chạy | P1 | `filter_pairs.py --check-leakage` báo 0 câu trùng/gần trùng benchmark; tỷ lệ đạt khi duyệt tay được ghi vào `training/experiments.md` |
| T21 | `mine_negatives.py`: hard negative bằng e5 gốc + BM25 | T20 | 2 | P1 | Test: negative không trùng positive, không cùng trang với positive; mỗi câu có đủ số negative cấu hình |
| T22 | `train_embedding.py` + exp_001 (MNRL), exp_002 (MNRL + hard negative); train trên GTX 1650 (dữ liệu riêng) hoặc Kaggle/Colab (dữ liệu mở) | T21 | 6 | P1 | Chạy khói trên CPU với 50 cặp xanh; checkpoint lưu được; điểm validation của từng exp ghi ở `experiments.md` |
| T23 | So sánh embedding: e5-small gốc, e5 fine-tune, Vietnamese_Embedding_v2 trên 200 câu | T18, T22 | 3 | P1 | `make_tables.py` sinh bảng từ JSON; không có số gõ tay |
| T24 | So sánh LLM 1.7B và 4B: chạy `run_generation.py`, chấm tay đúng/trung thành/trích dẫn, đo tok/s, RAM, VRAM | T15, T16 | 4 + 6 (chấm tay) | P1 | Bảng chấm có đủ 200 × 2 dòng; file đo tài nguyên cho cả hai model |
| | **Cộng W3** | | **39** | | **Mốc M2 (benchmark) và M3 (đánh giá, fine-tune)** |

## Tuần 4 (10–15/12): tích hợp, P2, đóng gói, báo cáo

| ID | Task | Phụ thuộc | Giờ | Ưu tiên | Bằng chứng hoàn thành (test) |
|---|---|---|---|---|---|
| T25 | Chọn model embedding trong cài đặt; đổi model thì lập chỉ mục lại; chặn trộn vector khác chiều | T22 | 3 | P1 | Test: đổi model → `vector_indexes.status='stale'` rồi `ready`; tìm kiếm dùng đúng index |
| T26 | Quiz trắc nghiệm (sinh bằng Qwen từ chunk, JSON có kiểm tra, UI làm bài và chấm) | T15 | 6 | P2 | Test: JSON sai định dạng bị loại và thử lại tối đa 2 lần; mỗi câu gắn `chunk_id`; pytest-qt chạy hết một bài quiz |
| T27 | Flashcard (sinh, xem, đánh dấu nhớ/chưa nhớ; SM-2 nếu kịp) | T26 | 4 | P2 | Test: tạo, sửa, xoá thẻ; nếu có SM-2 thì test bảng giá trị của thuật toán |
| T28 | Đo hiệu năng: thời gian ingest/100 trang, peak RAM/VRAM, thời gian tới token đầu | T15 | 3 | P1 | `eval/results/perf.json` + bảng trong báo cáo |
| T29 | Đóng gói PyInstaller onedir (windowed), hook `llama_cpp`, model ngoài exe, màn hình báo thiếu model | T15, T17 | 6 | P0 | Chạy exe trên tài khoản Windows khác hoặc máy ảo chưa cài Python: tạo notebook, thả PDF, hỏi, bấm trích dẫn được. Ghi dung lượng thư mục build |
| T30 | Xử lý lỗi, log, thông báo tiếng Việt; chế độ CPU dự phòng khi GPU lỗi | T29 | 3 | P0 | Test: thiếu model → hộp thoại hướng dẫn; ép lỗi nạp GPU → chạy CPU và hiện cảnh báo |
| T31 | Tài liệu cuối: README, CHANGELOG, kiến trúc, chương đánh giá trong báo cáo, video demo | tất cả | 8 | P0 | Kiểm theo `07-tieu-chi-nghiem-thu.md` mốc M5 |
| T32 | Dự phòng sửa lỗi | – | 5 | – | – |
| | **Cộng W4** | | **38** | | **Mốc M4 (P2) và M5 (nộp bài)** |

**Tổng ước tính: khoảng 162 giờ** (cả phần bạn viết và chấm benchmark), trung bình khoảng 40 giờ/tuần. Con số này khá cao cho một sinh viên còn học các môn khác, nên:
- Nếu sau W1 tốc độ thực tế thấp hơn khoảng 30% so với kế hoạch, bỏ T27 (flashcard) và rút T26 xuống còn quiz cơ bản.
- Nếu tới 6/12 benchmark chưa đủ 200 câu, chạy đánh giá trên số câu đã có và ghi rõ số câu trong báo cáo. Không bịa thêm câu.

## Đồ thị phụ thuộc (rút gọn)

```mermaid
flowchart LR
  T01 --> T02 --> T03 & T04 & T05
  T05 --> T06 --> T07
  T04 --> T07
  T03 & T07 --> T08 --> T09
  T01 --> T10
  T07 & T09 --> T11
  T10 & T11 --> T12 --> T13 --> T14
  T03 --> T14
  T09 & T10 & T11 & T12 & T13 & T14 --> T15
  T09 --> T16
  T15 --> T17 & T26 & T28 & T29
  T15 & T16 --> T18 & T24
  T10 & T16 --> T20 --> T21 --> T22 --> T23 & T25
  T18 --> T23
  T11 --> T19
  T26 --> T27
  T29 --> T30 --> T31
```
