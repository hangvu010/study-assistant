# 02. Kiến trúc chi tiết

## 1. Nguyên tắc thiết kế

1. **Tách lớp rõ ràng.** UI chỉ gọi tầng dịch vụ (`services`); tầng dịch vụ gọi các module lõi; module lõi không import gì từ Qt. Nhờ vậy mọi module lõi test được bằng `pytest` mà không cần mở cửa sổ.
2. **Một model nặng tại một thời điểm.** `ModelManager` là nơi duy nhất được nạp LLM, embedding lớn và reranker. Muốn nạp model nặng mới thì phải giải phóng model nặng cũ trước.
3. **Luồng UI không làm việc nặng.** Đọc file, tách từ, embedding, gọi LLM đều chạy trong worker (QThread). Kết quả trả về luồng UI bằng signal.
4. **Vị trí nguồn đi theo dữ liệu từ đầu đến cuối.** Mỗi khối văn bản mang số trang/slide/tiêu đề ngay từ lúc trích xuất; chunk, kết quả tìm kiếm, ngữ cảnh và trích dẫn đều giữ thông tin này. Không có bước nào phải đoán lại số trang.
5. **Có interface ở mọi chỗ có thể thay công nghệ.** Ví dụ: `DocumentLoader` cho PDF (PyMuPDF có thể đổi sang pypdfium2 nếu vướng license), `LLMEngine` (CUDA, Vulkan hoặc CPU), `Embedder` (e5-small gốc hoặc bản fine-tune).

## 2. Sơ đồ module

```mermaid
flowchart TB
  subgraph UI["ui (PySide6)"]
    MW[MainWindow]
    NB[NotebookPanel]
    SP[SourcePanel<br/>kéo thả, trạng thái file]
    CP[ChatPanel<br/>stream, trích dẫn bấm được]
    VW[SourceViewer<br/>QPdfView / text view]
    ST[StudyPanel<br/>quiz, flashcard - P2]
    SET[SettingsDialog]
  end

  subgraph SVC["services (điều phối, chạy trong worker)"]
    WK[workers.py<br/>IngestWorker, ChatWorker]
    IS[IngestService]
    QS[QAService / RAGPipeline]
    SS[StudyService - P2]
    MM[ModelManager<br/>1 model nặng tại 1 thời điểm]
  end

  subgraph CORE["module lõi (không phụ thuộc Qt)"]
    LD[ingest.loaders<br/>pdf, docx, pptx, txt, md]
    NM[ingest.normalize<br/>NFC, header/footer]
    CH[ingest.chunker<br/>~450 token, overlap ~60]
    VT[nlp.vi_tokenize<br/>underthesea]
    TC[nlp.token_counter]
    FTS[index.fts<br/>SQLite FTS5]
    EMB[index.embedder<br/>sentence-transformers]
    VEC[index.faiss_store]
    RET[retrieval<br/>bm25, dense, rrf, rerank]
    CTX[retrieval.context<br/>ngân sách 2000-2500 token]
    LLM[llm.engine<br/>llama-cpp-python]
    PR[llm.prompts]
    CIT[llm.citations<br/>kiểm tra, từ chối]
  end

  subgraph STORE["storage"]
    DB[(SQLite app.db)]
    FA[(FAISS: 1 file / notebook / model)]
    FS[(files/: bản sao tài liệu)]
    MD[(models/llm, embedding, reranker)]
  end

  subgraph EVAL["eval và training (chạy bằng script, ngoài UI)"]
    BR[eval.runner]
    MT[eval.metrics]
    TG[training.data_gen]
    TR[training.train_embedding]
  end

  MW --> NB & SP & CP & VW & ST & SET
  SP --> WK --> IS
  CP --> WK --> QS
  ST --> SS
  IS --> LD --> NM --> CH
  CH --> TC
  IS --> VT --> FTS
  IS --> EMB --> VEC
  QS --> RET --> FTS & VEC
  RET --> CTX --> PR --> LLM --> CIT
  QS --> MM
  IS --> MM
  MM --> EMB & LLM
  FTS --> DB
  VEC --> FA
  IS --> FS
  MM --> MD
  BR --> QS & RET & MT
  TG --> LLM
  TR --> EMB
```

## 3. Luồng dữ liệu

### 3.1. Nạp tài liệu (ingest)

```mermaid
sequenceDiagram
  participant U as Người dùng
  participant UI as SourcePanel (luồng UI)
  participant W as IngestWorker (QThread)
  participant L as Loader
  participant C as Chunker
  participant T as vi_tokenize
  participant E as Embedder (CPU)
  participant DB as SQLite
  participant F as FAISS

  U->>UI: Thả file vào notebook N
  UI->>DB: documents(status='pending'), sao chép file vào files/
  UI->>W: enqueue(document_id)
  W->>DB: kiểm tra sha256 trùng trong N → bỏ qua nếu trùng
  W->>L: load(path) → ParsedDocument (các Block có page/slide/heading)
  L-->>W: blocks
  W->>W: normalize (NFC, bỏ header/footer lặp, gộp dòng gãy)
  W->>C: chunk(blocks) → Chunk(text, page_start, page_end, ...)
  W->>T: tách từ từng chunk → text_seg ("thuật_toán sắp_xếp ...")
  W->>DB: INSERT chunks + chunks_fts (một transaction)
  W->>E: encode_passages(["passage: " + text]) theo batch
  E-->>W: vectors (n × 384, đã chuẩn hoá L2)
  W->>F: add_with_ids(vectors, chunk_ids) rồi ghi file index
  W->>DB: documents.status='indexed', số chunk, thời gian
  W-->>UI: signal progress(%) / finished / error
```

Ghi chú:
- Lỗi ở bất kỳ bước nào: rollback transaction, `status='error'` và lưu thông báo lỗi. FAISS chỉ được ghi sau khi SQLite commit thành công; nếu ghi FAISS lỗi thì đánh dấu notebook cần lập chỉ mục lại.
- PDF không có lớp chữ (scan): báo "Không trích được văn bản – cần OCR (chưa hỗ trợ)". Không đoán.
- Embedding chạy trên CPU để GPU dành cho LLM. e5-small đủ nhẹ: trên máy Linux của mình, 64 chunk khoảng 340 token mất 2,2 giây [Đã đo trên máy box, CPU khác máy bạn; đo lại ở T09].

### 3.2. Hỏi đáp (query)

```mermaid
sequenceDiagram
  participant U as Người dùng
  participant CP as ChatPanel
  participant W as ChatWorker
  participant R as Retriever
  participant X as ContextBuilder
  participant M as LLMEngine (GPU)
  participant V as CitationValidator
  participant DB as SQLite

  U->>CP: Câu hỏi q trong notebook N
  CP->>W: ask(N, q)
  W->>R: bm25(N, tách_từ(q), k=10)
  W->>R: dense(N, "query: "+q, k=10)
  R->>R: RRF(k=60) → top 10 hợp nhất
  opt Bật reranker (P1)
    R->>R: cross-encoder chấm (q, chunk) → sắp lại
  end
  R-->>W: top 5 chunk + điểm
  alt Không có chunk nào vượt ngưỡng bằng chứng
    W-->>CP: "Không tìm thấy thông tin này trong tài liệu của notebook."
  else Có bằng chứng
    W->>X: build(q, hits, budget=2000-2500 token Qwen)
    X-->>W: prompt + danh sách nguồn [1..k] kèm vị trí
    W->>M: generate(prompt, stream)
    M-->>CP: từng token (signal)
    W->>V: validate(answer, sources)
    V-->>W: trích dẫn hợp lệ / bị loại / cờ "thiếu trích dẫn"
    W->>DB: lưu message + citations + retrieval_json
    W-->>CP: câu trả lời cuối, trích dẫn bấm được
  end
  U->>CP: Bấm [2]
  CP->>CP: SourceViewer mở tài liệu, nhảy tới trang/slide
```

Quy tắc trích dẫn:
- Ngữ cảnh đưa vào LLM có dạng `[Nguồn k] (Tên tài liệu – trang p)` trước mỗi chunk. LLM được yêu cầu trích dẫn bằng `[k]` hoặc `[Nguồn k]`.
- `CitationValidator` chỉ giữ các trích dẫn có `k` nằm trong danh sách nguồn đã đưa vào. Trích dẫn ngoài danh sách bị loại và được ghi log. Vị trí trang **lấy từ metadata của chunk**, không lấy từ chữ LLM viết ra.
- Câu trả lời không có trích dẫn hợp lệ nào thì hiển thị cảnh báo "Câu trả lời chưa được dẫn nguồn".
- Chunk trải qua hai trang thì hiển thị "trang 12–13".

### 3.3. Đánh giá (eval)

```mermaid
flowchart LR
  Q[eval/benchmark/questions.jsonl<br/>200 câu, giữ riêng] --> MAP[Ánh xạ gold<br/>doc + trang + trích đoạn → chunk_id]
  CFG[configs/exp_00x.yaml] --> RUN
  MAP --> RUN[eval.runner]
  RUN --> RR[Truy hồi: BM25 / dense / hybrid / hybrid+rerank]
  RR --> M1["Recall@5, MRR@10, nDCG@5, độ trễ"]
  RUN --> GEN[Sinh câu trả lời: 1.7B / 4B]
  GEN --> SHEET[Bảng chấm tay<br/>đúng, trung thành, trích dẫn]
  GEN --> PERF[tok/s, peak RAM, peak VRAM]
  M1 & SHEET & PERF --> RES["eval/results/exp_00x/*.json + máy, commit, cấu hình"]
  RES --> TAB[scripts/make_tables.py → bảng Markdown cho báo cáo]
```

- Nhãn gold lưu theo `(tài liệu, trang, đoạn trích)` chứ không theo `chunk_id`, để đổi cách chia chunk không làm hỏng nhãn. Script ánh xạ sang `chunk_id` bằng độ trùng văn bản.
- Mọi bảng trong báo cáo sinh tự động từ file JSON kết quả. Không gõ số bằng tay.

## 4. Mô hình luồng (threading)

| Luồng | Việc | Ghi chú |
|---|---|---|
| UI (main) | Vẽ giao diện, nhận signal | Không gọi model, không đọc file lớn |
| `IngestWorker` (1 QThread, hàng đợi) | Đọc, chia, tách từ, embedding, ghi chỉ mục | Xử lý tuần tự từng file; có cờ huỷ |
| `ChatWorker` (1 QThread) | Truy hồi, gọi LLM, kiểm tra trích dẫn | Sở hữu duy nhất đối tượng `Llama` (llama.cpp không an toàn khi gọi từ nhiều luồng) |
| SQLite | Mỗi luồng một kết nối riêng, bật WAL | Tránh khoá khi ingest và chat cùng lúc |

Khi ingest và chat chạy cùng lúc: embedding e5-small (CPU, nhẹ) và LLM (GPU) có thể cùng tồn tại. Riêng **Vietnamese_Embedding_v2 và Qwen3-4B chỉ dùng trong script đánh giá**, nạp lần lượt, không bao giờ cùng lúc với LLM khác.

## 5. Lược đồ SQLite (`app.db`)

Bật `PRAGMA foreign_keys=ON`, `journal_mode=WAL`. Bảng `schema_version` quản lý migration.

| Bảng | Cột chính | Ghi chú |
|---|---|---|
| `notebooks` | `id` PK, `name` UNIQUE, `description`, `embedding_model_id` FK→models, `created_at`, `updated_at` | Mỗi notebook gắn một model embedding |
| `documents` | `id` PK, `notebook_id` FK (ON DELETE CASCADE), `title`, `file_name`, `stored_path`, `file_type` (pdf/docx/pptx/txt/md), `sha256`, `n_pages`, `status` (pending/parsing/indexed/error), `error_msg`, `parser_name`, `parser_version`, `added_at`, `indexed_at` | UNIQUE(`notebook_id`, `sha256`) |
| `chunks` | `id` PK, `notebook_id` FK, `document_id` FK CASCADE, `ord`, `text`, `text_seg`, `page_start`, `page_end`, `slide_no`, `heading_path`, `para_start`, `para_end`, `n_tokens`, `text_hash` | `notebook_id` lặp lại để lọc nhanh; INDEX(`notebook_id`), INDEX(`document_id`) |
| `chunks_fts` | FTS5 external content: `text_seg`, `content='chunks'`, `content_rowid='id'`, `tokenize="unicode61 remove_diacritics 0 tokenchars '_'"` | Trigger AFTER INSERT/DELETE/UPDATE trên `chunks` để đồng bộ. Truy vấn luôn JOIN `chunks` và lọc `notebook_id` |
| `models` | `id` PK, `kind` (llm/embedding/reranker), `name`, `path`, `sha256`, `dim`, `max_seq_len`, `exp_id` (NULL nếu là model gốc), `added_at` | Ghi rõ model fine-tune thuộc thí nghiệm nào |
| `vector_indexes` | `id` PK, `notebook_id` FK, `model_id` FK, `dim`, `path`, `n_vectors`, `status` (ready/stale/building), `built_at` | UNIQUE(`notebook_id`, `model_id`). FAISS `IndexIDMap2(IndexFlatIP)` dùng `chunk_id` làm id |
| `chat_sessions` | `id` PK, `notebook_id` FK CASCADE, `title`, `created_at` | |
| `chat_messages` | `id` PK, `session_id` FK CASCADE, `role` (user/assistant), `content`, `model_id`, `refused` (0/1), `tokens_in`, `tokens_out`, `latency_ms`, `first_token_ms`, `retrieval_json`, `created_at` | `retrieval_json` lưu chunk_id + điểm để truy vết |
| `message_citations` | `id` PK, `message_id` FK CASCADE, `marker` (số k), `chunk_id` FK, `document_id`, `page_start`, `page_end`, `slide_no`, `valid` (0/1) | |
| `flashcards` (P2) | `id` PK, `notebook_id` FK, `chunk_id` FK NULL, `front`, `back`, `source` (auto/manual), `created_at` | |
| `review_state` (P2) | `card_id` PK FK, `ease` (mặc định 2,5), `interval_days`, `repetitions`, `due_at`, `last_reviewed_at` | Cho SM-2 nếu kịp |
| `review_logs` (P2) | `id` PK, `card_id` FK, `grade` (0–5), `reviewed_at` | |
| `quizzes` (P2) | `id` PK, `notebook_id` FK, `title`, `created_at`, `model_id` | |
| `quiz_questions` (P2) | `id` PK, `quiz_id` FK CASCADE, `chunk_id` FK, `question`, `options_json`, `answer_index`, `explanation` | Mỗi câu gắn chunk nguồn |
| `quiz_attempts` (P2) | `id` PK, `quiz_id` FK, `started_at`, `finished_at`, `score` | |
| `quiz_answers` (P2) | `attempt_id` FK, `question_id` FK, `chosen_index`, `correct` | |
| `app_settings` | `key` PK, `value_json` | n_gpu_layers, đường dẫn model, nhiệt độ... |

Kết quả đánh giá **không** lưu trong `app.db`; chúng nằm ở `eval/results/` dưới dạng JSON/CSV để commit và sinh bảng.

## 6. Interface giữa các module

Đây là đặc tả hợp đồng (chữ ký hàm và kiểu dữ liệu), chưa phải code triển khai.

```python
# core/types.py — dataclass dùng chung, không phụ thuộc Qt
@dataclass(frozen=True)
class Locator:            # vị trí trong tài liệu gốc
    page_start: int | None = None   # PDF, đánh số từ 1
    page_end: int | None = None
    slide_no: int | None = None     # PPTX, từ 1
    heading_path: str | None = None # DOCX/MD: "Chương 2 > 2.3 Quicksort"
    para_start: int | None = None
    para_end: int | None = None

@dataclass
class Block:              # đơn vị nhỏ nhất loader trả về
    text: str
    kind: Literal["heading", "paragraph", "list", "table", "code", "notes"]
    level: int | None     # cấp tiêu đề nếu là heading
    locator: Locator

@dataclass
class ParsedDocument:
    title: str
    file_type: str
    n_pages: int | None
    blocks: list[Block]
    warnings: list[str]   # ví dụ: "trang 7 không có chữ"

@dataclass
class Chunk:
    document_id: int
    ord: int
    text: str
    n_tokens: int
    locator: Locator

@dataclass
class Hit:
    chunk_id: int
    score: float
    rank: int
    source: Literal["bm25", "dense", "rrf", "rerank"]

@dataclass
class SourceRef:
    marker: int           # [k] trong prompt
    chunk_id: int
    document_title: str
    locator: Locator

@dataclass
class Answer:
    text: str
    citations: list[SourceRef]      # chỉ trích dẫn hợp lệ
    invalid_markers: list[int]
    refused: bool
    stats: dict                     # tokens, latency, first_token_ms

# Hợp đồng các module
class DocumentLoader(Protocol):
    extensions: tuple[str, ...]
    def load(self, path: Path) -> ParsedDocument: ...

class Chunker(Protocol):
    def chunk(self, doc: ParsedDocument, document_id: int) -> list[Chunk]: ...
    # mục tiêu 450 token, overlap 60, không vượt max_seq_len của embedder (512) kể cả tiền tố

class TokenCounter(Protocol):
    def count(self, text: str) -> int: ...
    # 2 bản: theo tokenizer embedding (chia chunk) và theo tokenizer Qwen (ngân sách prompt)

class ViTokenizer(Protocol):
    def segment(self, text: str) -> str: ...   # "thuật_toán sắp_xếp"

class LexicalIndex(Protocol):
    def add(self, chunks: list[tuple[int, str]]) -> None: ...      # (chunk_id, text_seg)
    def delete_document(self, document_id: int) -> None: ...
    def search(self, notebook_id: int, query_seg: str, k: int = 10) -> list[Hit]: ...

class Embedder(Protocol):
    model_id: int; dim: int; max_seq_len: int
    def encode_passages(self, texts: list[str]) -> np.ndarray: ...  # tự thêm "passage: " với e5
    def encode_queries(self, texts: list[str]) -> np.ndarray: ...   # tự thêm "query: "

class VectorIndex(Protocol):
    def add(self, ids: np.ndarray, vectors: np.ndarray) -> None: ...
    def remove(self, ids: np.ndarray) -> None: ...
    def search(self, vector: np.ndarray, k: int = 10) -> list[Hit]: ...
    def save(self) -> None: ...; def load(self) -> None: ...

class Reranker(Protocol):
    def rerank(self, query: str, hits: list[Hit], texts: dict[int, str], top_n: int = 5) -> list[Hit]: ...

def rrf(rankings: list[list[Hit]], k: int = 60, top_n: int = 10) -> list[Hit]: ...

class ContextBuilder(Protocol):
    def build(self, question: str, hits: list[Hit], budget_tokens: int = 2400) -> tuple[str, list[SourceRef]]: ...

class LLMEngine(Protocol):
    def load(self, model_path: Path, n_ctx: int = 4096, n_gpu_layers: int = -1) -> None: ...
    def unload(self) -> None: ...
    def generate(self, system: str, user: str, *, temperature: float = 0.4,
                 max_tokens: int = 768, on_token: Callable[[str], None] | None = None,
                 cancel: threading.Event | None = None) -> GenerationResult: ...
    def count_tokens(self, text: str) -> int: ...

class CitationValidator(Protocol):
    def validate(self, raw_answer: str, sources: list[SourceRef]) -> Answer: ...

class ModelManager(Protocol):
    def acquire(self, kind: Literal["llm", "embedding", "reranker"], model_id: int) -> object: ...
    def release(self, kind: str) -> None: ...
    # quy tắc: tối đa 1 model "nặng" (LLM, embedding > 300M tham số, reranker lớn) cùng lúc

class RAGPipeline(Protocol):
    def ask(self, notebook_id: int, question: str, *, use_reranker: bool = False,
            on_token: Callable[[str], None] | None = None) -> Answer: ...
```

## 7. Cấu hình LLM (theo spec)

| Tham số | Giá trị | Ghi chú |
|---|---|---|
| Model | Qwen3-1.7B Q4_K_M | 1,11 GB |
| `n_ctx` | 4096 | KV cache f16 = 448 MiB [Đã đo trên box, khớp công thức 2 × 28 layer × 8 KV head × 128 × 2 byte × 4096] |
| Thinking | Tắt | Tự dựng prompt ChatML và kết thúc bằng `<\|im_start\|>assistant\n<think>\n\n</think>\n\n`, tương đương `enable_thinking=False` của template Qwen3. Đã chạy thử: không sinh nội dung suy nghĩ |
| `temperature` | 0,4 (khoảng 0,3–0,5) | Xem cờ ở `05-rui-ro.md` R11: Qwen khuyến nghị 0,7 cho chế độ không suy nghĩ |
| `top_p`, `top_k`, `presence_penalty` | 0,8 / 20 / 1,5 | Theo khuyến nghị trên model card Qwen3 cho model lượng tử hoá |
| `max_tokens` | 768 | Đảm bảo hệ thống + ngữ cảnh + câu hỏi + trả lời < 4096 |
| `stop` | `<\|im_end\|>` | |
| `n_gpu_layers` | -1 (tất cả) cho 1.7B; cấu hình được | 4B có thể phải đẩy một phần (xem `05-rui-ro.md`) |

Ngân sách token trong prompt: hệ thống khoảng 200 + ngữ cảnh 2000–2500 + câu hỏi khoảng 100 + trả lời tối đa 768 ≈ 3600 < 4096. Ngân sách ngữ cảnh **đếm bằng tokenizer của Qwen** (`llm.tokenize`), vì 450 token theo tokenizer của e5 không bằng 450 token của Qwen. Nếu 5 chunk vượt ngân sách thì bỏ chunk hạng thấp nhất trước, không cắt giữa câu.

## 8. Tìm kiếm từ khoá cho tiếng Việt

- Mỗi chunk được tách từ bằng `underthesea.word_tokenize(text, format="text")` → "Thuật_toán sắp_xếp nhanh ...", chuyển chữ thường, lưu vào `text_seg`.
- Tokenizer FTS5: `unicode61 remove_diacritics 0 tokenchars '_'`. Mình đã chạy thử và thấy hai điều:
  - Mặc định của FTS5 **bỏ dấu**, nên "ma", "mà", "má" bị coi là một từ. Với tiếng Việt phải đặt `remove_diacritics 0`.
  - Không có `tokenchars '_'` thì "thuật_toán" bị tách lại thành "thuật" và "toán", mất tác dụng tách từ.
- Câu hỏi đi qua cùng bộ tách từ; các từ được nối bằng `OR` và xếp hạng bằng `bm25()` của FTS5. Ký tự đặc biệt của cú pháp FTS5 được escape.
- Thí nghiệm phụ (P1, nếu kịp): thêm cột theo âm tiết (không tách từ) và so sánh trong bảng BM25.

## 9. Điểm mở rộng đã chừa sẵn

- `DocumentLoader` cho OCR (P3) cắm vào không đổi pipeline.
- `Embedder` nhận bất kỳ model sentence-transformers nào; `vector_indexes` tách theo model nên đổi model không trộn vector.
- `LLMEngine` có thể thay bằng server `llama-server` cục bộ nếu cần tách tiến trình.

## 10. Hiện trạng code (cập nhật 01/12/2026, trên nền MVP 25/11)

Phần này mô tả **code đang có**, khác bản thiết kế đầy đủ ở trên ở đâu và vì sao. Mục tiêu MVP: nhỏ, dễ đọc, Vũ Hà giải thích được từng module khi bảo vệ.

### 10.1. Luồng thực tế

```mermaid
flowchart LR
  PDF[PDF] --> L[loaders/pdf.py<br/>chữ theo trang] --> N[normalize.py<br/>NFC, bỏ header/footer]
  N --> C[chunker.py<br/>450/60 token e5, cắt theo câu + tiêu đề]
  C --> S[vi_tokenize.segment<br/>underthesea] --> DB[(SQLite chunks + chunks_fts)]
  C --> E[embedder.py<br/>passage: + e5-small CPU] --> F[(FAISS notebook_N.faiss)]
  Q[Câu hỏi] --> B[fts.search BM25 top 10]
  Q --> D[embedder query: + faiss_store.search top 10]
  B & D --> G{cosine cao nhất<br/>>= 0,80?}
  G -- không --> R[Từ chối, không gọi LLM]
  G -- có --> RRF[fusion.rrf k=60 → 5 đoạn] --> X[context.py<br/>≤ 2400 token Qwen, đánh số Nguồn k]
  X --> P[prompts.chatml<br/>think rỗng] --> LLM[engine.py Qwen3-1.7B Q4_K_M] --> V[citations.validate<br/>bỏ k bịa, trang từ metadata]
```

DOCX và PPTX vào cùng chỗ với PDF, qua `load_document`, rồi cùng chunker. `page_start` của đoạn sau là trang (hoặc số đoạn/slide) của phần nội dung mới, không phải của 60 token gối. Bấm trích dẫn PDF gọi `QPdfView` với chỉ số `page_start - 1`. Nếu đoạn trích tìm được trên trang, app tô highlight trên bản sao tạm, không sửa file gốc.

### 10.2. Bảng module

| File | Dòng lệnh chính | Ghi chú |
|---|---|---|
| `config.py` | hằng số: 450/60, 10/10/5, k=60, 2400, ngưỡng 0,80, tham số Qwen | Một chỗ duy nhất để đổi số |
| `core/types.py` | `Page`, `Chunk`, `Hit`, `Source`, `Answer` | PDF dùng số trang. DOCX/PPTX thêm `label` / `locator`, không thêm lớp `Block` riêng |
| `core/model_manager.py` | `get("llm")` giải phóng model nặng khác trước khi nạp | e5-small coi là nhẹ (đúng mục 4) |
| `storage/migrations/0001_init.sql`, `storage/db.py` | 3 bảng gốc + FTS5 + bảng `messages`, cột `chunks.locator` và `documents.kind` | Không dùng ORM. Cột mới thêm trong `connect()`, chạy lại không lỗi |
| `ingest/loaders/pdf.py`, `docx.py`, `pptx.py`, `ingest/normalize.py`, `ingest/chunker.py`, `ingest/service.py` | Đọc → làm sạch (PDF) → chia → tách từ → lưu → embedding | `page_start` bỏ qua phần gối. FAISS chỉ ghi sau khi SQLite commit |
| `nlp/vi_tokenize.py`, `nlp/token_counter.py` | Tách từ + chuyển câu hỏi thành truy vấn FTS5 an toàn; đếm token e5 bằng `tokenizer.json` | Có danh sách từ dừng ngắn cho câu hỏi |
| `index/fts.py`, `index/embedder.py`, `index/faiss_store.py` | BM25 lọc notebook; e5 có tiền tố; `IndexIDMap2(IndexFlatIP)` | FAISS đọc/ghi qua `serialize_index` để tránh lỗi đường dẫn có dấu trên Windows |
| `retrieval/fusion.py`, `retrieval/context.py`, `retrieval/pipeline.py` | RRF, ngân sách token, `RAGPipeline.ask()` | |
| `llm/prompts.py`, `llm/engine.py`, `llm/citations.py` | ChatML + `<think>\n\n</think>`, stream, kiểm tra `[k]` | |
| `ui/chat_view.py`, `ui/main_window.py`, `ui/pdf_pane.py`, `ui/highlight.py`, `ui/wrapping.py` | Một khung chat Markdown. Trích dẫn và PDF ở dưới. Highlight trên bản sao | `answer_view` là bí danh của khung chat cho test cũ |
| `cli.py` | `add`, `ask`, `list` | Dùng để thử và demo không cần UI |

### 10.3. Khác thiết kế ở đâu, vì sao

| Thiết kế (mục 2–6) | Code MVP | Lý do |
|---|---|---|
| `IngestWorker` + `ChatWorker` hai luồng | `IngestWorker` và `AskWorker`, mỗi luồng một kết nối SQLite | Đã tách để hỏi trong lúc nạp. `ModelManager.hold()` và khóa file FAISS giữ llama.cpp và chỉ mục không bị gọi song song |
| FAISS 1 file / notebook / **model** + bảng `vector_indexes`, `models` | 1 file / notebook, chưa có 2 bảng đó | MVP chỉ có một model embedding. Thêm lại khi làm T25 (đổi model embedding) |
| Bảng chat, citations, settings | Có bảng `messages` (câu hỏi, câu trả lời, JSON trích dẫn). Chưa có bảng settings | Lịch sử theo notebook, hiện lại khi chọn sổ |
| Ngưỡng bằng chứng (chưa ghi số) | `MIN_DENSE_SCORE = 0,80` trên cosine e5 của đoạn giống nhất | Đo trên PDF mẫu: câu có đáp án ≥ 0,837, câu ngoài tài liệu ≤ 0,777 [box]. Phải hiệu chỉnh lại trên benchmark thật |
| Từ chối 2 lớp | Lớp 1: cổng cosine (không gọi LLM). Lớp 2: LLM viết đúng câu từ chối → `refused=True` | Đã test cả hai lớp riêng rẽ (`test_mvp.py`) |
| Loader DOCX/PPTX/TXT/MD, QPdfView | DOCX (heading + số đoạn), PPTX (số slide) và `QPdfView` đã có. TXT/MD chưa | PDF vẫn là đường đã đo 10/10 trang. DOCX/PPTX chưa đưa vào cổng MVP |
