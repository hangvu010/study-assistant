# 06. Chiến lược fine-tune embedding

Mục tiêu: fine-tune `intfloat/multilingual-e5-small` cho tìm kiếm trên tài liệu môn học tiếng Việt, rồi chứng minh bằng số đo trên benchmark 200 câu là bản fine-tune tốt hơn (hoặc không tốt hơn) bản gốc và `AITeamVN/Vietnamese_Embedding_v2`.

## 0. Quy tắc dữ liệu (bắt buộc)

1. **Tài liệu môn học, giáo trình, ghi chú cá nhân và mọi thứ sinh ra từ chúng (chunk, cặp câu hỏi–đoạn, hard negative) không rời khỏi máy bạn.** Không upload lên Colab, Kaggle, Hugging Face hay Google Drive.
2. Cloud (Colab/Kaggle) chỉ nhận dữ liệu có giấy phép mở rõ ràng (ví dụ CC BY-SA) hoặc dữ liệu tự viết. Ghi giấy phép vào `training/experiments.md`.
3. Benchmark 200 câu không bao giờ được dùng để train hay chọn checkpoint.
4. Trọng số model fine-tune từ dữ liệu riêng có thể "nhớ" vài đoạn văn bản. Mặc định chỉ lưu cục bộ; chỉ đẩy lên repo HF private nếu bạn đồng ý.

Hệ quả (đã nêu ở `05-rui-ro.md` R09): **thí nghiệm chính train cục bộ trên GTX 1650**; cloud dùng cho thí nghiệm phụ với dữ liệu mở.

> **CẬP NHẬT 25/11/2026 (ADR 0002, đóng R09):** Vũ Hà chốt rằng quy tắc 1–2 ở trên chỉ áp dụng cho **app cuối** của người dùng. Trong lúc phát triển, giáo trình và cặp câu hỏi–đoạn sinh từ giáo trình **được phép** đưa lên **Kaggle (nơi train chính, 30 giờ GPU/tuần)** hoặc Colab. GTX 1650 trở thành phương án dự phòng. Vẫn không commit giáo trình có bản quyền lên repo công khai; token để trong Kaggle/Colab Secrets.

## 1. Pipeline sinh dữ liệu (chạy cục bộ)

```mermaid
flowchart LR
  A[Tài liệu môn học<br/>trên máy bạn] --> B[Chunker của app<br/>~450 token]
  B --> C[Lọc chunk<br/>≥ 80 token, bỏ mục lục, trang bìa]
  C --> D[Qwen3-1.7B hoặc 4B sinh 2 câu hỏi/chunk<br/>JSON, tiếng Việt]
  D --> E[Lọc tự động]
  E --> F[Chống rò rỉ benchmark]
  F --> G[Duyệt tay mẫu ngẫu nhiên]
  G --> H[pairs.jsonl<br/>training/data/private/ - không commit]
  H --> I[Khai thác hard negative]
  I --> J[train / val]
```

### 1.1. Sinh câu hỏi

- Model: Qwen3-1.7B (đã có trong app). Có thể dùng Qwen3-4B cho chất lượng tốt hơn, nhưng chạy riêng, không cùng lúc với model khác.
- Với mỗi chunk, yêu cầu sinh 2 câu hỏi thuộc các dạng: định nghĩa, giải thích, so sánh, áp dụng. Câu hỏi phải trả lời được **chỉ bằng đoạn đó**; viết như sinh viên hỏi thật, không chép nguyên câu trong đoạn.
- Đầu ra JSON: `{"questions": [{"q": "...", "type": "..."}]}`. JSON sai thì thử lại tối đa 2 lần rồi bỏ.
- Để đạt 2–5 nghìn cặp cần khoảng 1.500–3.000 chunk (tức vài môn học), tính cả tỷ lệ bị lọc.
- Thời gian chạy: **chưa biết.** Trước khi chạy hết, đo trên 20 chunk rồi ngoại suy. Không ước đoán trước.

### 1.2. Lọc tự động

| Bộ lọc | Quy tắc |
|---|---|
| Định dạng | JSON hợp lệ; câu hỏi 5–40 từ; kết thúc bằng "?" hoặc là câu hỏi rõ ràng |
| Ngôn ngữ | Tỷ lệ ký tự tiếng Việt/Latin hợp lệ ≥ 95% (loại câu lẫn chữ Hán) |
| Chép nguyên văn | Loại câu có > 60% 4-gram trùng với chunk (quá dễ cho BM25, không dạy được gì) |
| Trả lời được | Hỏi lại LLM "Đoạn văn có đủ thông tin để trả lời câu hỏi không? CÓ/KHÔNG". Giữ câu trả lời CÓ |
| Nhất quán khi tìm lại | Với e5 gốc, chunk nguồn phải nằm trong top 50 của chính câu hỏi đó. Ngưỡng rộng để không chỉ giữ lại câu dễ |
| Trùng lặp | Cosine giữa hai câu hỏi ≥ 0,95 thì giữ một |

### 1.3. Chống rò rỉ benchmark

- Loại câu hỏi tổng hợp có cosine ≥ 0,85 với bất kỳ câu nào trong benchmark, hoặc có độ trùng Jaccard 5-gram ký tự ≥ 0,5.
- Các chunk là **gold** của benchmark không được làm positive, cũng không được làm hard negative trong dữ liệu train (giữ riêng ở mức đoạn văn).
- `filter_pairs.py --check-leakage` phải báo 0 vi phạm trước mỗi lần train. Kết quả lưu kèm thí nghiệm.

### 1.4. Thế nào là "đã kiểm tra"

Duyệt tay toàn bộ 2–5 nghìn cặp không khả thi trong một tháng. Đề xuất:
- Mọi cặp phải qua lọc tự động.
- **Duyệt tay một mẫu ngẫu nhiên 200 cặp** (hoặc 10%, lấy số lớn hơn), chấm Đạt/Không đạt theo hướng dẫn ở `training/README.md`.
- Báo cáo tỷ lệ đạt kèm khoảng tin cậy 95%. Nếu tỷ lệ đạt < 80% thì siết bộ lọc rồi sinh lại.

Đây là cách hiểu chữ "verified" trong spec. Nếu bạn muốn duyệt tay toàn bộ thì cần thêm khoảng 10–20 giờ [Ước tính].

## 2. Quy tắc chia train / val / test

| Tập | Nguồn | Dùng để |
|---|---|---|
| train | Khoảng 90% cặp tổng hợp, **chia theo tài liệu** (hoặc theo chương nếu chỉ có ít tài liệu) | Train |
| val | Khoảng 10% cặp tổng hợp, từ tài liệu/chương **khác** với train | Chọn checkpoint, dừng sớm |
| test | Benchmark 200 câu viết tay | Báo cáo cuối. Không dùng để chọn model |

- Chia theo tài liệu/chương (không chia ngẫu nhiên theo cặp), vì các chunk liền kề chồng lấn 60 token; chia ngẫu nhiên sẽ làm val trông tốt hơn thực tế.
- Truy hồi trên benchmark chỉ tính 170 câu có đáp án. 30 câu không có đáp án dùng để chỉnh ngưỡng từ chối và tính tỷ lệ từ chối đúng.
- Thí nghiệm phụ (nếu kịp): `exp_004` train bỏ hẳn các tài liệu có trong benchmark, để đo khả năng tổng quát sang tài liệu chưa thấy.

## 3. Khai thác hard negative

Dùng `sentence_transformers.util.mine_hard_negatives` (có sẵn trong bản 6.3.0, đã kiểm tra chữ ký hàm):
- Model khai thác: e5-small gốc (`query_prompt="query: "`, `corpus_prompt="passage: "`), FAISS.
- Bỏ qua 10 hạng đầu (`range_min=10`), lấy trong khoảng tới hạng 50 (`range_max=50`), để tránh lấy phải "negative" thực ra cũng đúng.
- `relative_margin=0.05`: negative phải kém positive ít nhất 5% điểm.
- **Loại thêm theo cấu trúc** (tự viết): chunk liền kề cùng tài liệu (`ord ± 1`, vì chồng lấn văn bản), chunk cùng trang với positive, chunk là gold của benchmark.
- Tuỳ chọn: lọc thêm bằng cross-encoder mmarco, bỏ negative có điểm gần bằng positive.
- Số negative: 1 (exp_002) và 3 (exp_003).
- Duyệt tay 50 bộ ba (câu hỏi, positive, negative) để kiểm tra không có negative sai.

## 4. Siêu tham số khởi điểm

Đây là điểm xuất phát hợp lý, **chưa phải giá trị tối ưu đã kiểm chứng**. Mỗi thay đổi tạo một `exp_00x` mới.

| Tham số | Giá trị | Ghi chú |
|---|---|---|
| Model gốc | `intfloat/multilingual-e5-small` | 118 triệu tham số, 384 chiều |
| Prompt | `prompts={"query": "query: ", "passage": "passage: "}` | `SentenceTransformerTrainingArguments` 6.3.0 có tham số `prompts` |
| `max_seq_length` | 512 (đoạn), câu hỏi tự ngắn | Khớp chunk 450 token |
| Loss | `MultipleNegativesRankingLoss` (exp_001); `CachedMultipleNegativesRankingLoss` với `mini_batch_size=8` (exp_002, exp_003) | Bản Cached cho batch lớn với VRAM 4 GB |
| Batch size | 32 (GTX 1650) / 128 (T4 16 GB) | Batch lớn hơn → nhiều in-batch negative hơn |
| `batch_sampler` | `NO_DUPLICATES` | Tránh hai cặp cùng câu trong một batch |
| Learning rate | 3e-5; quét {2e-5, 5e-5} nếu kịp | |
| Epoch | 2 | Dữ liệu nhỏ dễ overfit; dừng sớm theo val |
| Warmup | 10% số bước | |
| Weight decay | 0,01 | |
| Độ chính xác | `fp16=True` | GTX 1650 và T4 không hỗ trợ bf16 |
| Gradient checkpointing | Bật nếu hết VRAM | |
| Đánh giá giữa chừng | `InformationRetrievalEvaluator` trên val, mỗi 0,25 epoch | Chọn checkpoint theo nDCG@10 trên val |
| `save_total_limit` | 2 | |
| Seed | 42; nếu kịp chạy thêm 2 seed để báo độ dao động | |

## 5. Danh sách thí nghiệm

| ID | Nội dung | Chạy ở đâu | Ưu tiên |
|---|---|---|---|
| exp_000 | Mốc không train: BM25, e5-small gốc, Vietnamese_Embedding_v2, hybrid, hybrid + rerank | Máy bạn | P1 |
| exp_001 | e5-small + MNRL (chỉ in-batch negative) | Máy bạn (GTX 1650) | P1 |
| exp_002 | + 1 hard negative, CachedMNRL | Máy bạn | P1 |
| exp_003 | + 3 hard negative | Máy bạn | P1 |
| exp_004 | Như exp tốt nhất nhưng bỏ tài liệu có trong benchmark | Máy bạn | Tuỳ chọn |
| exp_005 | Train trước trên dữ liệu mở (Wikipedia tiếng Việt), sau đó fine-tune cục bộ | Kaggle/Colab + máy bạn | Tuỳ chọn |

Mỗi thí nghiệm có:
- `training/configs/exp_00x.yaml`: toàn bộ siêu tham số và đường dẫn dữ liệu.
- `eval/results/exp_00x/`: `metrics.json` kèm git commit, sha256 file dữ liệu, seed, GPU, driver, thời gian train, peak VRAM.
- Một dòng trong `training/experiments.md`: ngày, mục đích, kết quả chính, nhận xét. Ghi cả thí nghiệm thất bại.

## 6. Đánh giá

- Chỉ số: Recall@5, MRR@10, nDCG@5, độ trễ truy vấn (ms, trung vị và p95) trên 170 câu có đáp án của benchmark.
- Câu tổng hợp nhiều đoạn/nhiều tài liệu có nhiều gold. Recall@5 = tỷ lệ gold có trong top 5. nDCG dùng độ liên quan nhị phân.
- Báo cáo kèm **khoảng tin cậy 95% bằng bootstrap** (1000 lần lấy mẫu lại câu hỏi), và **kiểm định bootstrap ghép cặp** giữa bản gốc và bản fine-tune. 170 câu là ít, nên chênh lệch nhỏ có thể chỉ là nhiễu.
- Báo cáo theo từng loại câu hỏi (định nghĩa, giải thích, ...), không chỉ số trung bình.
- Bảng sinh tự động bằng `scripts/make_tables.py`.

## 7. Thời gian và giới hạn của Colab / Kaggle (tra ngày 19/11/2026)

| | Google Colab (miễn phí) | Kaggle Notebooks |
|---|---|---|
| GPU | T4 nếu còn suất; Google không công bố hạn mức | GPU T4 ×2 (mỗi card 16 GB) |
| Hạn mức | Không công bố, thay đổi theo thời gian và mức dùng; hết suất có thể phải chờ | **30 giờ GPU/tuần** ("hoặc đôi khi cao hơn"), làm mới hằng tuần |
| Thời gian một phiên | Tối đa 12 giờ, có thể bị ngắt sớm hơn | 12 giờ (CPU/GPU) |
| Idle timeout | Có, không công bố con số | Tài liệu ghi 20 phút cho phiên chỉnh sửa; trang khác ghi 60 phút. Hai trang mâu thuẫn |
| Lưu trữ | Mất khi phiên kết thúc; cần Drive hoặc HF | 20 GB tự lưu trong `/kaggle/working` |
| Điều kiện | Tài khoản Google | Xác minh số điện thoại mới dùng được GPU |
| Hoạt động bị cấm ở bản miễn phí | SSH, remote desktop, né giao diện notebook... | – |

Một số trang không chính thức (tháng 11/2026) cho biết Kaggle đã bỏ P100 từ 15/09/2026 và chỉ còn T4 ×2. Trang tài liệu chính thức của Kaggle vẫn còn nhắc P100, nên mình **chưa xác nhận** được thông tin này.

e5-small là model nhỏ; ước tính một thí nghiệm trên T4 chỉ mất vài phút tới dưới một giờ [Ước tính], nên giới hạn phiên không phải trở ngại chính. Trở ngại chính là quy tắc dữ liệu ở mục 0.

Nguồn: [Colab FAQ](https://research.google.com/colaboratory/faq.html), [Kaggle Notebooks docs](https://www.kaggle.com/docs/notebooks), [Kaggle efficient GPU usage](https://www.kaggle.com/docs/efficient-gpu-usage).

## 8. Lưu checkpoint lên HF private repo

- Chỉ áp dụng cho thí nghiệm cloud với dữ liệu mở; thí nghiệm cục bộ thì chỉ đẩy nếu bạn đồng ý (mục 0.4).
- `SentenceTransformerTrainingArguments(push_to_hub=True, hub_model_id="<user>/vi-study-e5-small-exp00x", hub_private_repo=True, save_total_limit=2)` (các tham số này có trong bản 6.3.0). Đẩy checkpoint ở mỗi lần lưu để không mất khi phiên bị ngắt.
- Token HF lưu trong **Colab Secrets** / **Kaggle Secrets**, không viết vào notebook, không commit.
- Chỉ đẩy trọng số model và file cấu hình, không đẩy dữ liệu train.
- Sau khi chọn được checkpoint tốt nhất: tải về `models/embedding/e5-small-ft-exp00x/`, ghi sha256 vào `models/manifest.json`.

## 9. Google Colab CLI: đánh giá thẳng

Tra ngày 19/11/2026 (chi tiết ở `05-rui-ro.md` R10):
- Là công cụ chính thức, có `colab new --gpu T4`, `colab run train.py`, `colab exec`, `colab upload/download`, `colab ssh`.
- **Không hỗ trợ Windows**; cần Linux/macOS và Python ≥ 3.12. Có thể chạy trong WSL, nhưng mình chưa thử.
- Với bản Colab miễn phí, FAQ cấm SSH và hạn chế việc né giao diện notebook. Vì vậy không dùng `colab ssh`. `colab run`/`exec` có lẽ được chấp nhận, nhưng FAQ không nói rõ.
- Đăng nhập trong WSL có thể vướng keyring; tài liệu gợi ý `--auth=adc`.

**Kết luận:** dùng được ở mức thử nghiệm cho exp_005 (dữ liệu mở), không phải đường chính. Cách thử trong WSL:

```bash
uv tool install google-colab-cli          # cần Python >= 3.12 trong WSL
colab new -s exp005 --gpu T4
colab install -s exp005 -r requirements/train.txt
colab upload -s exp005 training/configs/exp_005.yaml exp_005.yaml
colab exec -s exp005 -f training/train_embedding.py
colab download -s exp005 output/metrics.json eval/results/exp_005/metrics.json
colab stop -s exp005
```

**Phương án notebook (dự phòng, chạy được ngay):** `training/notebooks/exp_00x_colab.ipynb` gồm các ô:
1. `!nvidia-smi` để kiểm tra GPU.
2. Cài `requirements/train.txt` (ghim phiên bản).
3. Đọc token HF từ Secrets; đăng nhập.
4. Tải dữ liệu mở (dataset HF công khai hoặc file upload; không bao giờ là tài liệu môn học).
5. Chạy `train_embedding.py --config exp_00x.yaml` (cùng script với máy bạn, để kết quả so sánh được).
6. Đẩy checkpoint, in `metrics.json`.

Kaggle dùng cùng notebook đó, thay bước 3 bằng Kaggle Secrets và lưu ở `/kaggle/working`.

## 10. Train cục bộ trên GTX 1650 (đường chính)

1. Cài `torch==2.14.1+cu126` trong một venv **riêng cho training** (tách khỏi venv app dùng torch CPU), rồi kiểm tra `torch.cuda.is_available()` và `torch.cuda.get_arch_list()` có `sm_75`.
2. Chạy thử khói 50 cặp trên CPU, sau đó 200 cặp trên GPU, ghi peak VRAM (`torch.cuda.max_memory_allocated`).
3. Nếu hết VRAM: giảm `mini_batch_size` của CachedMNRL xuống 4, bật gradient checkpointing, hoặc giảm `max_seq_length` xuống 384 (ghi lại thay đổi).
4. Đóng app (để giải phóng LLM khỏi VRAM) trước khi train.
