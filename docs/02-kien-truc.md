# 02 — Kiến trúc

```
file -> loader -> Block -> chunker -> Chunk
                                  |-> SQLite (chữ + FTS5 + lịch sử)
                                  |-> vector (e5, nếu đã cài) -> FAISS lúc hỏi
câu hỏi -> lớp từ chối 1
        -> BM25 và vector
        -> RRF
        -> lớp từ chối 2 (không có đoạn thì dừng)
        -> Qwen3 (nếu có file GGUF)
        -> Citation lấy từ bảng chunks
        -> UI: nút trích dẫn -> QPdfView
```

Mỗi hộp là một module nhỏ để giải thích riêng lúc bảo vệ.

| Module | Việc |
| --- | --- |
| `loaders/` | Đưa mọi file về `Block` (chữ + nhãn nguồn). |
| `chunker.py` | Cửa sổ 450 tiếng, gối 60. `page_start` là trang của tiếng mới. |
| `segment.py` | underthesea, cụm từ nối bằng `_` cho FTS5. |
| `store.py` | SQLite: sổ, tài liệu, đoạn, vector, tin nhắn. |
| `rrf.py` | Gộp hạng BM25 và hạng vector. |
| `embed.py` | e5-small trên CPU, có tiền tố `query:` / `passage:`. |
| `llm.py` | llama-cpp, thinking tắt. |
| `model_manager.py` | Một model nặng. |
| `refusal.py` | Hai lớp từ chối. |
| `pipeline.py` | Nối các bước. Chữ ghi vào SQLite trước khi embed. |
| `jobs.py` | Nạp và hỏi, có `CancelToken`, không phụ thuộc Qt. |
| `ui/workers.py` | Hai `QThread`. |
| `ui/pdf_pane.py` | `QPdfView`, đổi trang 1-based sang chỉ số 0. |
| `check_env.py` | Python, gói, driver, VRAM. |
| `scripts/bench_llm.py` | Số đo LLM trên máy đang chạy. |

## Vì sao hai luồng nhưng một model

Luồng nạp đọc file và ghi chữ mà không cần GPU. Luồng hỏi tìm BM25 ngay trên phần đã ghi. Đoạn embed và đoạn sinh chữ đều đi qua `ModelManager`: model cũ được `close()` trước khi model mới được dựng. UI không đứng im vì việc nặng không chạy trên luồng giao diện.

FAISS không giữ một chỉ mục toàn cục. Mỗi lần hỏi, `store.search_dense` dựng `IndexFlatIP` từ blob trong SQLite, dưới khóa của store. Chỉ mục sống lâu sẽ đua với luồng nạp đang thêm vector.

## Vì sao chưa có model vẫn chạy

`runtime.py` trả factory `None` khi thiếu `sentence-transformers` hoặc thiếu file GGUF. Pipeline bỏ bước đó. BM25 vẫn trả đoạn. Câu chữ ghi rõ là chưa có Qwen, không giả vờ là model đã trả lời.

## Đường dẫn Windows

`paths.normalize_path` đưa về NFC. `pathlib` và `sqlite3` nhận `str` Unicode. Không encode sang mbcs. Máy Linux trong repo này đã thử tên `Tài liệu ôn/chương 1.pdf`. Windows 11 chưa chạy trong môi trường này — xem mục còn lại ở cuối `07-danh-gia.md`.
