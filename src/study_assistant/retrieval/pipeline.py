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
from study_assistant.ingest.chunker import is_heading
from study_assistant.llm import citations, prompts
from study_assistant.retrieval.context import build_context
from study_assistant.retrieval.fusion import rrf
from study_assistant.storage import db
from study_assistant.study.quiz import spread_order

MAX_HISTORY_TURNS = 2

_OVERVIEW_HINTS = (
    "mục lục", "chỉ mục", "tổng quan", "tóm tắt tài liệu", "tài liệu này nói về",
    "nội dung chính", "gồm những phần nào", "có những phần nào",
    "table of contents", "overview", "what is this document about", "summarize this",
)
_FOLLOWUP_HINTS = (
    "nó", "cái đó", "điều đó", "bước này", "bước trên", "phần đó", "phần này",
    "rõ hơn", "chi tiết hơn", "cho ví dụ", "ví dụ thêm", "lấy ví dụ", "ý trên", "tiếp theo",
    "it", "that", "this step", "more details", "explain more",
)


def is_overview_question(question: str) -> bool:
    q = " ".join(question.casefold().split())
    return any(hint in q for hint in _OVERVIEW_HINTS)


def is_followup_question(question: str) -> bool:
    q = " ".join(question.casefold().split())
    return len(q.split()) <= 4 or any(hint in q for hint in _FOLLOWUP_HINTS)


class RAGPipeline:
    def __init__(self, conn, models: ModelManager, faiss_dir: Path | None = None,
                 min_dense_score: float = config.MIN_DENSE_SCORE):
        self.conn = conn
        self.models = models
        self.faiss_dir = faiss_dir or config.faiss_dir()
        self.min_dense_score = min_dense_score

    def _allowed_chunk_ids(self, notebook_id: int, document_ids: list[int] | None) -> set[int] | None:
        if document_ids is None:
            return None
        if not document_ids:
            return set()
        marks = ",".join("?" * len(document_ids))
        rows = self.conn.execute(
            f"SELECT id FROM chunks WHERE notebook_id = ? AND document_id IN ({marks})",
            [notebook_id, *document_ids],
        ).fetchall()
        return {r[0] for r in rows}

    def retrieve(
        self,
        notebook_id: int,
        question: str,
        document_ids: list[int] | None = None,
    ) -> tuple[list[Hit], list[Hit], list[Hit]]:
        """Trả về (5 đoạn sau RRF, kết quả BM25, kết quả vector). Tách riêng để test và đánh giá."""
        allowed = self._allowed_chunk_ids(notebook_id, document_ids)
        if allowed is not None and not allowed:
            return [], [], []
        bm25_hits, bm25_weight = fts.contextual_search(
            self.conn, notebook_id, question, k=config.TOP_K_EACH, document_ids=document_ids,
        )
        with self.models.hold():
            query_vec = self.models.get_embedder().encode_query(question)
        dense_hits = faiss_store.search(
            self.faiss_dir, notebook_id, query_vec, k=config.TOP_K_EACH, allowed_ids=allowed,
        )
        phrase_hits = fts.phrase_search(
            self.conn, notebook_id, question, k=config.TOP_K_FINAL, document_ids=document_ids,
        )
        if phrase_hits:
            fused = rrf(
                [bm25_hits, dense_hits, phrase_hits],
                top_n=config.TOP_K_EACH,
                weights=[bm25_weight, 1.0, 1.5],
            )[: config.TOP_K_FINAL]
            if phrase_hits[0].chunk_id not in {h.chunk_id for h in fused}:
                lead = Hit(phrase_hits[0].chunk_id, phrase_hits[0].score, 1)
                fused = [lead, *fused][: config.TOP_K_FINAL]
                fused = [Hit(h.chunk_id, h.score, rank) for rank, h in enumerate(fused, 1)]
        else:
            fused = rrf(
                [bm25_hits, dense_hits],
                top_n=config.TOP_K_EACH,
                weights=[bm25_weight, 1.0],
            )[: config.TOP_K_FINAL]
        # Bảo toàn đoạn giống nghĩa #1 của vector nếu RRF lỡ đẩy ra ngoài Top-K.
        if dense_hits and dense_hits[0].chunk_id not in {h.chunk_id for h in fused}:
            anchor = Hit(dense_hits[0].chunk_id, dense_hits[0].score, len(fused) + 1)
            if len(fused) >= config.TOP_K_FINAL:
                fused[-1] = anchor
            else:
                fused.append(anchor)
            fused = [Hit(h.chunk_id, h.score, rank) for rank, h in enumerate(fused, 1)]
        return fused, bm25_hits, dense_hits

    def _overview_sources(
        self,
        notebook_id: int,
        document_ids: list[int] | None = None,
    ) -> list[Source]:
        if document_ids is not None:
            if not document_ids:
                return []
            marks = ",".join("?" * len(document_ids))
            rows = self.conn.execute(
                f"SELECT c.id, c.text, c.page_start, c.page_end, c.locator, d.title, d.path"
                f" FROM chunks c JOIN documents d ON d.id = c.document_id"
                f" WHERE c.notebook_id = ? AND c.document_id IN ({marks})"
                " ORDER BY c.document_id, c.ord",
                [notebook_id, *document_ids],
            ).fetchall()
        else:
            rows = self.conn.execute(
                "SELECT c.id, c.text, c.page_start, c.page_end, c.locator, d.title, d.path"
                " FROM chunks c JOIN documents d ON d.id = c.document_id"
                " WHERE c.notebook_id = ? ORDER BY c.document_id, c.ord",
                (notebook_id,),
            ).fetchall()
        if not rows:
            return []

        # Ưu tiên gom danh sách tiêu đề mục (heading) toàn tài liệu để không bỏ sót đề mục lớn.
        headings: list[tuple[dict, str]] = []
        seen: set[str] = set()
        for row in rows:
            for raw_line in str(row["text"]).splitlines():
                line = " ".join(raw_line.split())
                if not line or (line.startswith("[") and line.endswith("]")):
                    continue
                if is_heading(line):
                    key = line.casefold()
                    if key not in seen:
                        seen.add(key)
                        headings.append((dict(row), line))
        if len(headings) >= 3:
            capped = headings[:40]
            group_count = min(config.TOP_K_FINAL, len(capped))
            base, rem = divmod(len(capped), group_count)
            sources: list[Source] = []
            offset = 0
            for idx in range(group_count):
                span = base + (1 if idx < rem else 0)
                bucket = capped[offset : offset + span]
                offset += span
                first_row = bucket[0][0]
                last_row = bucket[-1][0]
                lines = [
                    f"- {title} (tr. {meta['page_start']})"
                    for meta, title in bucket
                ]
                sources.append(Source(
                    0,
                    int(first_row["id"]),
                    first_row["title"],
                    int(first_row["page_start"]),
                    int(last_row["page_end"]),
                    "\n".join(lines),
                    first_row["path"],
                    first_row["locator"],
                ))
            return sources

        ids = [r["id"] for r in rows]
        picked_idx = sorted(spread_order(len(ids), config.TOP_K_FINAL)[: config.TOP_K_FINAL])
        chosen = [ids[i] for i in picked_idx]
        found = db.get_sources(self.conn, chosen)
        return [found[cid] for cid in chosen if cid in found]

    def _recent_history(self, notebook_id: int) -> list[tuple[str, str]]:
        """Lấy tối đa MAX_HISTORY_TURNS cặp hỏi–đáp gần nhất (bỏ lượt bị từ chối)."""
        rows = db.list_messages(self.conn, notebook_id)
        pairs: list[tuple[str, str]] = []
        pending_user: str | None = None
        for row in rows:
            role, content = row["role"], str(row["content"] or "").strip()
            if role == "user":
                pending_user = content
            elif role == "assistant" and pending_user is not None:
                if content and config.REFUSAL_TEXT not in content:
                    pairs.append((pending_user[:180], content[:180]))
                pending_user = None
        recent: list[tuple[str, str]] = []
        for u, a in pairs[-MAX_HISTORY_TURNS:]:
            recent.append(("user", u))
            recent.append(("assistant", a))
        return recent

    def ask(
        self,
        notebook_id: int,
        question: str,
        on_token: Callable[[str], None] | None = None,
        cancel: threading.Event | None = None,
        document_ids: list[int] | None = None,
    ) -> Answer:
        if cancel is not None and cancel.is_set():
            return Answer("Đã hủy.", stats={"cancelled": True})
        if document_ids is not None and not document_ids:
            return Answer(
                "Chưa chọn nguồn tài liệu nào. Hãy đánh dấu ít nhất một tài liệu ở thanh bên trái.",
                refused=True,
                stats={"reason": "chưa chọn nguồn"},
            )
        t0 = time.perf_counter()
        history = self._recent_history(notebook_id)
        retrieval_query = question
        if history and is_followup_question(question):
            last_user = next((c for r, c in reversed(history) if r == "user"), "")
            if last_user and not is_overview_question(question):
                retrieval_query = f"{last_user} {question}"

        if is_overview_question(question):
            ranked = self._overview_sources(notebook_id, document_ids=document_ids)
            retrieval_ms = round((time.perf_counter() - t0) * 1000)
            best_dense = 1.0 if ranked else 0.0
            if not ranked:
                answer = Answer(config.REFUSAL_TEXT, refused=True,
                                stats={"retrieval_ms": retrieval_ms, "best_dense": 0.0,
                                       "reason": "không có tài liệu"})
                self._remember(notebook_id, question, answer)
                return answer
        else:
            if document_ids is None:
                fused, bm25_hits, dense_hits = self.retrieve(notebook_id, retrieval_query)
            else:
                fused, bm25_hits, dense_hits = self.retrieve(
                    notebook_id, retrieval_query, document_ids=document_ids,
                )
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
            history_tokens = llm.count_tokens("\n".join(c for _, c in history)) if history else 0
            budget = max(800, config.CONTEXT_BUDGET - history_tokens)
            context, used = build_context(ranked, llm.count_tokens, budget=budget)
            user_msg = prompts.user_message(context, question, history=history)
            prompt = prompts.chatml(prompts.SYSTEM_PROMPT, user_msg)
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
