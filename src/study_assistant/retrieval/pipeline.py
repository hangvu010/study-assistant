"""RAG = Retrieval-Augmented Generation: TÌM đoạn liên quan rồi mới cho LLM VIẾT câu trả lời.

Các bước của ask():
  1. Tìm bằng từ khoá (BM25) -> 10 đoạn.
  2. Tìm bằng nghĩa (vector e5 + FAISS) -> 10 đoạn.
  3. Cổng bằng chứng: đoạn giống nhất vẫn không đủ giống -> từ chối luôn, không gọi LLM.
  4. Hợp nhất bằng RRF, giữ 5 đoạn.
  5. Ghép ngữ cảnh có đánh số nguồn, gọi Qwen3, kiểm tra trích dẫn.
"""
import time
from collections.abc import Callable
from pathlib import Path

from study_assistant import config
from study_assistant.core.model_manager import ModelManager
from study_assistant.core.types import Answer, Hit
from study_assistant.index import faiss_store, fts
from study_assistant.llm import citations, prompts
from study_assistant.retrieval.context import build_context
from study_assistant.retrieval.fusion import rrf
from study_assistant.storage import db


class RAGPipeline:
    def __init__(self, conn, models: ModelManager, faiss_dir: Path | None = None,
                 min_dense_score: float = config.MIN_DENSE_SCORE):
        self.conn = conn
        self.models = models
        self.faiss_dir = faiss_dir or config.faiss_dir()
        self.min_dense_score = min_dense_score

    def retrieve(self, notebook_id: int, question: str) -> tuple[list[Hit], list[Hit], list[Hit]]:
        """Trả về (5 đoạn sau RRF, kết quả BM25, kết quả vector). Tách riêng để test và đánh giá."""
        bm25_hits = fts.search(self.conn, notebook_id, question, k=config.TOP_K_EACH)
        query_vec = self.models.get_embedder().encode_query(question)
        dense_hits = faiss_store.search(self.faiss_dir, notebook_id, query_vec, k=config.TOP_K_EACH)
        fused = rrf([bm25_hits, dense_hits], top_n=config.TOP_K_EACH)[: config.TOP_K_FINAL]
        return fused, bm25_hits, dense_hits

    def ask(self, notebook_id: int, question: str,
            on_token: Callable[[str], None] | None = None) -> Answer:
        t0 = time.perf_counter()
        fused, _bm25_hits, dense_hits = self.retrieve(notebook_id, question)
        retrieval_ms = round((time.perf_counter() - t0) * 1000)
        best_dense = dense_hits[0].score if dense_hits else 0.0

        # Lớp từ chối 1: không có đoạn nào đủ giống câu hỏi -> không hỏi LLM (tránh bịa).
        if not fused or best_dense < self.min_dense_score:
            return Answer(config.REFUSAL_TEXT, refused=True,
                          stats={"retrieval_ms": retrieval_ms, "best_dense": round(best_dense, 4),
                                 "reason": "không đủ bằng chứng"})

        found = db.get_sources(self.conn, [h.chunk_id for h in fused])
        ranked = [found[h.chunk_id] for h in fused if h.chunk_id in found]
        llm = self.models.get_llm()
        context, used = build_context(ranked, llm.count_tokens)
        prompt = prompts.chatml(prompts.SYSTEM_PROMPT, prompts.user_message(context, question))
        raw, gen_stats = llm.generate(prompt, on_token=on_token)

        # Lớp từ chối 2: LLM tự nói tài liệu không có thông tin. validate() nhận ra câu đó.
        answer = citations.validate(raw, used)
        answer.stats.update(gen_stats)
        answer.stats.update({"retrieval_ms": retrieval_ms, "best_dense": round(best_dense, 4),
                             "chunk_ids": [s.chunk_id for s in used]})
        return answer
