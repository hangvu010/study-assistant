# Bảng số liệu đánh giá (sinh tự động từ JSON)

- **Commit:** `856422a` · **Máy:** VuNguyenHa | Windows-11-10.0.26300-SP0 | Intel64 Family 6 Model 141 Stepping 1, GenuineIntel
- **Embedding:** `multilingual-e5-small` · **Chunk:** 300/50 · **Tài liệu:** 6 file (238 chunk, ingest 49.21 s)
- **Peak RSS truy hồi:** 1262 MB

## 1. So sánh 4 cấu hình truy hồi (170 câu có đáp án)

| Cấu hình | Recall@5 (95% CI) | Hit@5 (95% CI) | MRR@10 (95% CI) | nDCG@5 (95% CI) | Độ trễ p50 / p95 (ms) |
|---|---|---|---|---|---|
| `bm25_raw` | 0.835 [0.783, 0.885] | 0.888 [0.841, 0.935] | 0.723 [0.667, 0.779] | 0.731 [0.675, 0.783] | 3.2 / 5.72 |
| `dense` | 0.788 [0.730, 0.843] | 0.853 [0.800, 0.906] | 0.742 [0.691, 0.795] | 0.726 [0.674, 0.778] | 42.69 / 118.39 |
| `hybrid_raw_rrf` | 0.868 [0.821, 0.910] | 0.923 [0.882, 0.959] | 0.771 [0.718, 0.821] | 0.768 [0.718, 0.813] | 46.02 / 121.69 |
| `hybrid_app` | 0.868 [0.821, 0.910] | 0.923 [0.882, 0.959] | 0.771 [0.718, 0.821] | 0.768 [0.718, 0.813] | 186.65 / 311.28 |

## 2. Kết quả `hybrid_app` theo loại câu hỏi và cặp ngôn ngữ

| Nhóm | Số câu | Recall@5 | Hit@5 | MRR@10 | nDCG@5 |
|---|---|---|---|---|---|
| `cat:algorithm_formula` | 40 | 0.900 | 0.900 | 0.690 | 0.738 |
| `cat:definition` | 40 | 0.925 | 0.925 | 0.822 | 0.840 |
| `cat:explanation` | 40 | 0.975 | 0.975 | 0.843 | 0.876 |
| `cat:multi_chunk` | 30 | 0.853 | 0.967 | 0.829 | 0.784 |
| `cat:multi_doc` | 20 | 0.500 | 0.800 | 0.600 | 0.444 |
| `lang:vi-en` | 46 | 0.790 | 0.848 | 0.725 | 0.711 |
| `lang:vi-vi` | 124 | 0.897 | 0.952 | 0.788 | 0.789 |

## 3. Phân bố điểm cosine & quét ngưỡng từ chối Lớp 1 (200 câu)

- Có đáp án (170 câu): min `0.8239`, p50 `0.88`
- Không đáp án gần chủ đề (15 câu): p50 `0.87`, max `0.8735`
- Không đáp án ngoài chủ đề (15 câu): p50 `0.81`, max `0.8382`

| Ngưỡng `MIN_DENSE_SCORE` | Chế độ | Từ chối đúng (30) | Trong đó In-domain (15) | Out-domain (15) | Từ chối oan (170) | Balanced Acc | F1 Refusal |
|---|---|---|---|---|---|---|---|
| `0.70` | `dense_only` | 0.0% | 0.0% | 0.0% | 0.0% | 50.0% | 0.000 |
| `0.70` | `hybrid_gate` | 0.0% | 0.0% | 0.0% | 0.0% | 50.0% | 0.000 |
| `0.72` | `dense_only` | 0.0% | 0.0% | 0.0% | 0.0% | 50.0% | 0.000 |
| `0.72` | `hybrid_gate` | 0.0% | 0.0% | 0.0% | 0.0% | 50.0% | 0.000 |
| `0.74` | `dense_only` | 0.0% | 0.0% | 0.0% | 0.0% | 50.0% | 0.000 |
| `0.74` | `hybrid_gate` | 0.0% | 0.0% | 0.0% | 0.0% | 50.0% | 0.000 |
| `0.75` | `dense_only` | 3.3% | 0.0% | 6.7% | 0.0% | 51.7% | 0.065 |
| `0.75` | `hybrid_gate` | 3.3% | 0.0% | 6.7% | 0.0% | 51.7% | 0.065 |
| `0.76` | `dense_only` | 3.3% | 0.0% | 6.7% | 0.0% | 51.7% | 0.065 |
| `0.76` | `hybrid_gate` | 3.3% | 0.0% | 6.7% | 0.0% | 51.7% | 0.065 |
| `0.77` | `dense_only` | 3.3% | 0.0% | 6.7% | 0.0% | 51.7% | 0.065 |
| `0.77` | `hybrid_gate` | 3.3% | 0.0% | 6.7% | 0.0% | 51.7% | 0.065 |
| `0.78` | `dense_only` | 6.7% | 0.0% | 13.3% | 0.0% | 53.3% | 0.125 |
| `0.78` | `hybrid_gate` | 3.3% | 0.0% | 6.7% | 0.0% | 51.7% | 0.065 |
| `0.79` | `dense_only` | 6.7% | 0.0% | 13.3% | 0.0% | 53.3% | 0.125 |
| `0.79` | `hybrid_gate` | 3.3% | 0.0% | 6.7% | 0.0% | 51.7% | 0.065 |
| `0.80` | `dense_only` | 16.7% | 0.0% | 33.3% | 0.0% | 58.3% | 0.286 |
| `0.80` | `hybrid_gate` | 3.3% | 0.0% | 6.7% | 0.0% | 51.7% | 0.065 |
| `0.82` | `dense_only` | 40.0% | 6.7% | 73.3% | 0.0% | 70.0% | 0.571 |
| `0.82` | `hybrid_gate` | 3.3% | 0.0% | 6.7% | 0.0% | 51.7% | 0.065 |
| `0.85` | `dense_only` | 66.7% | 33.3% | 100.0% | 15.3% | 75.7% | 0.526 |
| `0.85` | `hybrid_gate` | 6.7% | 0.0% | 13.3% | 0.0% | 53.3% | 0.125 |

## 4. Kiểm chứng sinh câu trả lời `Qwen3-4B-Q4_K_M.gguf` (toàn bộ 200 câu)

| Chỉ số | Kết quả |
|---|---|
| Model | `Qwen3-4B-Q4_K_M.gguf` |
| Trích đúng trang (`answerable`) | 151/170 |
| Trích đúng chunk gold (`answerable`) | 148/170 |
| Từ chối oan (`wrongly_refused`) | 10 |
| Từ chối đúng (`unanswerable`) | 29/30 (gate1=1, llm2=28) |
| Trong đó In-domain (`unanswerable_in_domain`) | 14/15 |
| Trong đó Out-domain (`unanswerable_out_domain`) | 15/15 |
| Marker trích dẫn bịa (`invalid_markers`) | 1 |
| Nguồn dự phòng (`fallback_citations`) | 0 |
| Trung vị TTFT / tổng thời gian (ms) | 3845 / 6989 |
| Peak RSS | 2966 MB |

### Phân rã theo nhóm câu hỏi và cặp ngôn ngữ

| Nhóm | Số câu | Page Hit | Chunk Hit | Từ chối | Marker bịa |
|---|---|---|---|---|---|
| `cat:algorithm_formula` | 40 | 35/40 | 33/40 | 3 | 1 |
| `cat:definition` | 40 | 37/40 | 37/40 | 0 | 0 |
| `cat:explanation` | 40 | 37/40 | 37/40 | 1 | 0 |
| `cat:multi_chunk` | 30 | 29/30 | 29/30 | 1 | 0 |
| `cat:multi_doc` | 20 | 13/20 | 12/20 | 5 | 0 |
| `cat:unanswerable` | 30 | — | — | 29 | 0 |
| `lang:unanswerable_in_domain` | 15 | — | — | 14 | 0 |
| `lang:unanswerable_out_domain` | 15 | — | — | 15 | 0 |
| `lang:vi-en` | 46 | 40/46 | 37/46 | 4 | 0 |
| `lang:vi-vi` | 124 | 111/124 | 111/124 | 6 | 1 |

## 5. Đo hiệu năng LLM mặc định (`scripts/bench_llm.py`)

- Model: `Qwen3-4B-Q4_K_M.gguf` · GPU: `NVIDIA GeForce GTX 1650 with Max-Q Design` (driver `610.62`)
- TTFT: `0.461 s` · Decode: `30.543 tok/s` · Tổng: `7.926 s`
- RSS trước/đã nạp/sau đóng (MB): `21.5` / `2147.8` / `80.0` · Peak RSS: `2495.2 MB`
- VRAM trống trước/sau (MiB): `3938` / `3923`
