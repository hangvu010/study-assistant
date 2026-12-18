"""RAG = Retrieval-Augmented Generation: TÌM đoạn liên quan rồi mới cho LLM VIẾT câu trả lời.

Các bước của ask():
  1. Tìm bằng từ khoá (BM25) -> 10 đoạn.
  2. Tìm bằng nghĩa (vector e5 + FAISS) -> 10 đoạn.
  3. Cổng bằng chứng: đoạn giống nhất vẫn không đủ giống -> từ chối luôn, không gọi LLM.
  4. Hợp nhất bằng RRF, giữ 5 đoạn.
  5. Ghép ngữ cảnh có đánh số nguồn, gọi Qwen3, kiểm tra trích dẫn.
"""
import threading
import time
from collections.abc import Callable
from pathlib import Path

from study_assistant import config
from study_assistant.core.model_manager import ModelManager
from study_assistant.core.types import Answer, Hit, Source
from study_assistant.index import faiss_store, fts
from study_assistant.llm import citations, prompts
from study_assistant.retrieval.context import build_context
from study_assistant.retrieval.fusion import rrf
from study_assistant.storage import db
from study_assistant.study.quiz import spread_order

_OVERVIEW_HINTS = (
    "mục lục", "chỉ mục", "tổng quan", "tóm tắt tài liệu", "tài liệu này nói về",
    "nội dung chính", "gồm những phần nào", "có những phần nào",
    "table of contents", "overview", "what is this document about", "summarize this",
)


def is_overview_question(question: str) -> bool:
    q = " ".join(question.casefold().split())
    return any(hint in q for hint in _OVERVIEW_HINTS)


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
        with self.models.hold():
            query_vec = self.models.get_embedder().encode_query(question)
        dense_hits = faiss_store.search(self.faiss_dir, notebook_id, query_vec, k=config.TOP_K_EACH)
        fused = rrf([bm25_hits, dense_hits], top_n=config.TOP_K_EACH)[: config.TOP_K_FINAL]
        return fused, bm25_hits, dense_hits

    def _overview_sources(self, notebook_id: int) -> list[Source]:
        rows = self.conn.execute(
            "SELECT id FROM chunks WHERE notebook_id = ? ORDER BY document_id, ord",
            (notebook_id,),
        ).fetchall()
        if not rows:
            return []
        ids = [r[0] for r in rows]
        picked_idx = sorted(spread_order(len(ids), config.TOP_K_FINAL)[: config.TOP_K_FINAL])
        chosen = [ids[i] for i in picked_idx]
        found = db.get_sources(self.conn, chosen)
        return [found[cid] for cid in chosen if cid in found]

    def ask(self, notebook_id: int, question: str,
            on_token: Callable[[str], None] | None = None,
            cancel: threading.Event | None = None) -> Answer:
        if cancel is not None and cancel.is_set():
            return Answer("Đã hủy.", stats={"cancelled": True})
        t0 = time.perf_counter()
        if is_overview_question(question):
            ranked = self._overview_sources(notebook_id)
            retrieval_ms = round((time.perf_counter() - t0) * 1000)
            best_dense = 1.0 if ranked else 0.0
            if not ranked:
                answer = Answer(config.REFUSAL_TEXT, refused=True,
                                stats={"retrieval_ms": retrieval_ms, "best_dense": 0.0,
                                       "reason": "không có tài liệu"})
                self._remember(notebook_id, question, answer)
                return answer
        else:
            fused, bm25_hits, dense_hits = self.retrieve(notebook_id, question)
            retrieval_ms = round((time.perf_counter() - t0) * 1000)
            best_dense = dense_hits[0].score if dense_hits else 0.0
            best_bm25 = bm25_hits[0].score if bm25_hits else 0.0

            # Lớp từ chối 1: kết hợp cả điểm vector lẫn BM25 để không từ chối oan khi có từ khóa.
            dense_ok = best_dense >= self.min_dense_score
            bm25_ok = (
                best_bm25 >= config.MIN_BM25_SCORE
                and best_dense >= config.MIN_DENSE_WITH_BM25
            )
            if not fused or (not dense_ok and not bm25_ok):
                answer = Answer(config.REFUSAL_TEXT, refused=True,
                                stats={"retrieval_ms": retrieval_ms, "best_dense": round(best_dense, 4),
                                       "best_bm25": round(best_bm25, 4),
                                       "reason": "không đủ bằng chứng"})
                self._remember(notebook_id, question, answer)
                return answer

            found = db.get_sources(self.conn, [h.chunk_id for h in fused])
            ranked = [found[h.chunk_id] for h in fused if h.chunk_id in found]
        with self.models.hold():
            if cancel is not None and cancel.is_set():
                return Answer("Đã hủy.", stats={"cancelled": True, "retrieval_ms": retrieval_ms})
            llm = self.models.get_llm()
            context, used = build_context(ranked, llm.count_tokens)
            prompt = prompts.chatml(prompts.SYSTEM_PROMPT, prompts.user_message(context, question))
            raw, gen_stats = llm.generate(prompt, on_token=on_token, cancel=cancel)
        if cancel is not None and cancel.is_set():
            # Câu dở không ghi vào lịch sử, để lần hỏi sau không mang nửa câu bị cắt.
            return Answer("Đã hủy.", stats={**gen_stats, "cancelled": True, "retrieval_ms": retrieval_ms})

        # Lớp từ chối 2: LLM tự nói tài liệu không có thông tin. validate() nhận ra câu đó.
        answer = citations.validate(raw, used)
        if not answer.refused and not answer.citations and used:
            # Model đã trả lời từ ngữ cảnh nhưng quên viết [k]: vẫn hiện tối đa 3 nguồn đã dùng
            # để người dùng mở đối chiếu thay vì để panel Nguồn trống trơn.
            answer.citations = list(used[:3])
            answer.stats["fallback_citations"] = True
        answer.stats.update(gen_stats)
        answer.stats.update({"retrieval_ms": retrieval_ms, "best_dense": round(best_dense, 4),
                             "chunk_ids": [s.chunk_id for s in used]})
        self._remember(notebook_id, question, answer)
        return answer

    def _remember(self, notebook_id: int, question: str, answer: Answer) -> None:
        db.add_message(self.conn, notebook_id, "user", question, [])
        payload = [
            {
                "marker": src.marker,
                "chunk_id": src.chunk_id,
                "title": src.document_title,
                "path": src.path,
                "page_start": src.page_start,
                "page_end": src.page_end,
                "locator": src.locator,
                "quote": src.text[:400],
            }
            for src in answer.citations
        ]
        db.add_message(self.conn, notebook_id, "assistant", answer.text, payload)
