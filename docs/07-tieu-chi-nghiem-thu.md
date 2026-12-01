# 07. Tiêu chí nghiệm thu theo mốc

Mỗi tiêu chí phải kiểm tra được bằng lệnh, test hoặc file kết quả. "Mục tiêu" là ngưỡng mình đặt ra trước khi đo. Nếu đo thật không đạt, **ghi đúng số đo** vào CHANGELOG/báo cáo cùng nguyên nhân; không chỉnh số cho đẹp.

Mọi số đo hiệu năng lấy trên máy bạn (i5-11400H, GTX 1650 Max-Q, 8 GB), đã đóng trình duyệt, cắm sạc, chế độ điện năng "Best performance".

## M0 – Khung và đọc PDF (hạn 25/11)

| # | Tiêu chí | Cách kiểm tra | Ngưỡng |
|---|---|---|---|
| M0.1 | Môi trường đúng | `python scripts/check_env.py` | Tất cả mục OK (Python 3.12, FTS5, faiss, underthesea, PySide6, driver NVIDIA) |
| M0.2 | App mở được, 3 panel | `pytest -m ui tests/ui/test_main_window.py` | Xanh |
| M0.3 | Thả PDF tiếng Việt → thấy danh sách trang và chunk | Demo thủ công + `test_ingest_pipeline.py` | Số trang hiển thị = số trang thật của `vi_sample.pdf` |
| M0.4 | Số trang đúng | `test_loaders.py` | 100% khối văn bản mang đúng số trang trên fixture |
| M0.5 | UI không đơ khi ingest | Đồng hồ nhịp tim trong test | Độ trễ luồng UI lớn nhất < 200 ms trong lúc ingest PDF 50 trang |
| M0.6 | Unit test | `pytest -m "not model and not gpu"` | Xanh; mỗi module trong `ingest/`, `storage/`, `nlp/`, `index/fts.py` có test |
| M0.7 | Tài liệu | README có mục "Cài đặt" và "Chạy test"; CHANGELOG có mục M0 | Có |

## M1 – MVP (hạn 2/12, là cổng bắt buộc)

| # | Tiêu chí | Cách kiểm tra | Ngưỡng |
|---|---|---|---|
| M1.1 | Luồng đầy đủ PDF → embedding → truy hồi lai → Qwen3-1.7B → trả lời có trang | `pytest -m model tests/integration/test_mvp.py` | Xanh |
| M1.2 | Trích dẫn đúng trang | Trên 10 câu của `mini_benchmark.jsonl` | Mục tiêu ≥ 8/10 câu có ít nhất một trích dẫn trỏ đúng trang gold; ghi số thật |
| M1.3 | Không có trích dẫn bịa | `test_citations.py` + 10 câu trên | 0 trích dẫn hiển thị trỏ tới nguồn không có trong ngữ cảnh |
| M1.4 | Từ chối khi không có bằng chứng | 3 câu ngoài tài liệu trong `mini_benchmark.jsonl` | Mục tiêu 3/3 từ chối |
| M1.5 | Tách notebook | Test: hai notebook có tài liệu khác nhau | Câu hỏi trong notebook A không bao giờ trích nguồn của notebook B |
| M1.6 | Chạy offline | Tắt Wi-Fi, đặt `HF_HUB_OFFLINE=1`, chạy kịch bản demo | Thành công |
| M1.7 | Model chạy GPU | Log của `bench_llm.py` | Qwen3-1.7B: 28/28 layer trên GPU; ghi tok/s, thời gian tới token đầu, peak VRAM |
| M1.8 | Hiệu năng hỏi đáp | 10 câu, đo trung vị | Mục tiêu: token đầu ≤ 5 giây, câu trả lời đầy đủ ≤ 30 giây; ghi số thật |
| M1.9 | Bấm trích dẫn mở đúng trang | `test_citation_click.py` | Xanh |
| M1.10 | Báo cáo task | Mỗi task T09–T15 có báo cáo theo mẫu | Có |

Chưa đạt M1.1, M1.3, M1.5, M1.6 thì không làm tiếp T17 trở đi.

## M2 – Benchmark sẵn sàng (hạn 6/12)

| # | Tiêu chí | Cách kiểm tra | Ngưỡng |
|---|---|---|---|
| M2.1 | Đủ câu và đúng cơ cấu | `scripts/validate_benchmark.py` | 200 câu: 40/40/40/30/20/30 |
| M2.2 | Gold hợp lệ | Như trên | 100% câu có đáp án có ≥ 1 gold (tài liệu, trang, trích đoạn) ánh xạ được tới chunk |
| M2.3 | Tách biệt với dữ liệu train | `filter_pairs.py --check-leakage` | 0 vi phạm |
| M2.4 | Lưu trữ đúng quy tắc | Kiểm tra git | Nếu câu hỏi chứa trích đoạn có bản quyền thì nằm trong `eval/private/` và không bị commit |

## M3 – Đánh giá và fine-tune (hạn 9/12)

| # | Tiêu chí | Cách kiểm tra | Ngưỡng |
|---|---|---|---|
| M3.1 | Bảng kiến trúc truy hồi | `eval/results/exp_000/retrieval.json` + bảng sinh tự động | Có đủ 4 cấu hình: BM25, dense, hybrid, hybrid+rerank; đủ 4 chỉ số: Recall@5, MRR@10, nDCG@5, độ trễ |
| M3.2 | Bảng embedding | `exp_000` + exp fine-tune tốt nhất | Có e5-small gốc, e5-small fine-tune, Vietnamese_Embedding_v2; kèm khoảng tin cậy 95% |
| M3.3 | Fine-tune có kiểm soát | `training/experiments.md` | Ít nhất exp_001 và exp_002 chạy xong, có cấu hình, sha256 dữ liệu, seed, thời gian, peak VRAM |
| M3.4 | Kết luận trung thực | Báo cáo | Nêu rõ fine-tune tốt hơn, bằng hay kém, kèm kiểm định ghép cặp; không khẳng định nếu không có ý nghĩa thống kê |
| M3.5 | Bảng LLM 1.7B vs 4B | `eval/results/llm_compare/` | Có độ đúng, faithfulness, độ chính xác trích dẫn, tỷ lệ từ chối đúng (30 câu không đáp án), tok/s, peak RAM, peak VRAM, số layer trên GPU |
| M3.6 | Chấm tay đầy đủ | `eval/grading/*.csv` | 200 câu × 2 model; mỗi dòng có điểm đúng (0/1/2), trung thành (0/1), trích dẫn đúng (0/1) |
| M3.7 | Bảng hiệu năng | `eval/results/perf.json` | Thời gian ingest/100 trang, peak RAM, peak VRAM, thời gian tới token đầu |
| M3.8 | Dữ liệu train tổng hợp | `experiments.md` | 2.000–5.000 cặp sau lọc; tỷ lệ đạt khi duyệt tay ≥ 80% trên mẫu ≥ 200 cặp (nếu thấp hơn thì ghi rõ) |

## M4 – Công cụ học tập P2 (hạn 12/12, được phép cắt)

| # | Tiêu chí | Cách kiểm tra | Ngưỡng |
|---|---|---|---|
| M4.1 | Quiz | Test + demo | Sinh ≥ 5 câu từ một notebook; 100% câu có `chunk_id` nguồn bấm xem được; JSON hỏng không làm app crash |
| M4.2 | Chất lượng quiz | Chấm tay 20 câu | Ghi tỷ lệ câu đúng và có đáp án duy nhất (không đặt ngưỡng, chỉ báo cáo) |
| M4.3 | Flashcard | Test + demo | Tạo/sửa/xoá/ôn; nếu có SM-2 thì test bảng giá trị đúng thuật toán |

## M5 – Nộp bài (hạn 15/12)

| # | Tiêu chí | Cách kiểm tra | Ngưỡng |
|---|---|---|---|
| M5.1 | Exe chạy trên máy sạch | Tài khoản Windows khác hoặc máy ảo không có Python | Tạo notebook, thả PDF, hỏi, bấm trích dẫn đều được |
| M5.2 | Model ngoài exe | Cấu trúc thư mục bản build | `models/` nằm cạnh exe; thiếu model thì hiện hướng dẫn, không crash |
| M5.3 | Toàn bộ test | `pytest` (cả `model`, `gpu`, `ui`) trên máy bạn | Xanh; số test và thời gian chạy ghi trong CHANGELOG |
| M5.4 | Tài liệu | README, CHANGELOG, `02-kien-truc.md`, `nguon-tham-khao.md` | Khớp với code cuối; mọi model/dataset/thư viện có license |
| M5.5 | Báo cáo | Chương đánh giá | Mọi số liệu truy được về file trong `eval/results/`; có mục hạn chế và hướng mở rộng (OCR, fine-tune Qwen, tìm chéo notebook, bản đồ kiến thức) |
| M5.6 | Demo | Video 5–8 phút + kịch bản | Đủ luồng: tạo notebook → thả tài liệu → hỏi → trích dẫn → từ chối câu ngoài tài liệu → quiz (nếu có) |
| M5.7 | License | `LICENSE` + NOTICE | Đã quyết định R08 (AGPL hoặc thay PyMuPDF); có NOTICE cho PySide6 (LGPL) và các model |
