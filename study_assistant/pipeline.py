"""Nạp tài liệu và trả lời. Trích dẫn luôn lấy từ metadata của đoạn, không lấy từ chữ model tự viết."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from study_assistant.chunker import chunk_blocks
from study_assistant.constants import MAX_HITS
from study_assistant.jobs_token import CancelToken
from study_assistant.llm import strip_think
from study_assistant.loaders import load_document
from study_assistant.model_manager import ModelManager
from study_assistant.refusal import post_refuse, pre_refuse
from study_assistant.rrf import fuse
from study_assistant.store import Store
from study_assistant.types import Answer, Citation

_SYSTEM = (
    "Bạn là trợ lý học tập. Chỉ dùng các đoạn trích được đưa. "
    "Nếu đoạn trích không đủ, nói rằng tài liệu không có phần đó. "
    "Không bịa số trang. Trang đúng nằm ở nhãn trích dẫn, không phải ở trí nhớ của bạn."
)


def ingest_paths(
    store: Store,
    notebook_id: int,
    paths: list[str | Path],
    manager: ModelManager,
    embedder_factory: Callable[[], object],
    token: CancelToken | None = None,
    loader: Callable[[str | Path], object] = load_document,
) -> dict:
    """Ghi chữ vào SQLite trước, embed sau.

    Hỏi trong lúc nạp vẫn tìm được BM25 trên phần đã ghi. Vector đến sau,
    và ModelManager giữ khóa để không tải hai model cùng lúc.
    """
    prepared: list[tuple[object, list]] = []
    for path in paths:
        if token is not None and token.cancelled:
            return {"cancelled": True, "documents": len(prepared)}
        loaded = loader(path)
        chunks = chunk_blocks(loaded.blocks)
        prepared.append((loaded, chunks))
        store.replace_document(notebook_id, loaded, chunks)

    if embedder_factory is None:
        # BM25 đã ghi ở trên. Thiếu e5 thì không bịa vector.
        return {"cancelled": token is not None and token.cancelled, "documents": len(prepared)}
    if token is not None and token.cancelled:
        return {"cancelled": True, "documents": len(prepared)}

    with manager.use("embed", embedder_factory) as embedder:
        for loaded, chunks in prepared:
            if token is not None and token.cancelled:
                return {"cancelled": True, "documents": len(prepared)}
            if not chunks:
                continue
            document_id = _document_id(store, notebook_id, loaded.path)
            chunk_ids = store.chunk_ids_for_document(document_id)
            vectors = embedder.embed_passages([chunk.text for chunk in chunks])
            store.save_vectors(chunk_ids, vectors)
    return {"cancelled": False, "documents": len(prepared)}


def _document_id(store: Store, notebook_id: int, path: str) -> int:
    for row in store.list_documents(notebook_id):
        if row["path"] == path:
            return int(row["id"])
    raise LookupError(path)


def ask(
    store: Store,
    notebook_id: int,
    question: str,
    manager: ModelManager,
    embedder_factory: Callable[[], object],
    llm_factory: Callable[[], object],
    token: CancelToken | None = None,
) -> Answer:
    blocked = pre_refuse(question)
    if blocked is not None:
        answer = Answer(blocked, (), refused=True, layer=1)
        _persist(store, notebook_id, question, answer)
        return answer
    if token is not None and token.cancelled:
        return Answer("Đã hủy.", (), refused=False, cancelled=True)

    bm25_ids = store.search_bm25(notebook_id, question, limit=8)
    dense_ids: list[int] = []
    if embedder_factory is not None:
        with manager.use("embed", embedder_factory) as embedder:
            if token is not None and token.cancelled:
                return Answer("Đã hủy.", (), refused=False, cancelled=True)
            query_vector = embedder.embed_query(question)
        dense_ids = [chunk_id for chunk_id, _score in store.search_dense(notebook_id, query_vector, limit=8)]
    fused = [chunk_id for chunk_id, _score in fuse([bm25_ids, dense_ids])]
    chosen = fused[:MAX_HITS]

    missing = post_refuse(len(chosen))
    if missing is not None:
        answer = Answer(missing, (), refused=True, layer=2)
        _persist(store, notebook_id, question, answer)
        return answer
    if token is not None and token.cancelled:
        return Answer("Đã hủy.", (), refused=False, cancelled=True)

    citations = tuple(store.citations_for(chosen))
    if llm_factory is None:
        # Không có file GGUF thì đưa đúng đoạn đã tìm, không viết câu như thể model đã chạy.
        lines = [f"- {item.label}: {item.quote}" for item in citations]
        text = "Chưa có model Qwen trên máy này. Các đoạn tìm được:\n" + "\n".join(lines)
        answer = Answer(text, citations, refused=False, layer=None)
        _persist(store, notebook_id, question, answer)
        return answer
    messages = [{"role": "system", "content": _SYSTEM}]
    messages.extend(store.recent_dialogue(notebook_id, limit=4))
    messages.append({"role": "user", "content": _user_prompt(question, citations, store)})
    with manager.use("llm", llm_factory) as llm:
        if token is not None and token.cancelled:
            return Answer("Đã hủy.", (), refused=False, cancelled=True)
        raw = llm.complete(messages)
    text = strip_think(raw) or "Mình không viết được câu trả lời từ các đoạn này."
    answer = Answer(text, citations, refused=False, layer=None)
    _persist(store, notebook_id, question, answer)
    return answer


def _user_prompt(question: str, citations: tuple[Citation, ...], store: Store) -> str:
    lines = []
    for index, citation in enumerate(citations, start=1):
        lines.append(f"[{index}] {citation.label} — {citation.name}\n{store.chunk_text(citation.chunk_id)}")
    context = "\n\n".join(lines)
    return f"Đoạn trích:\n{context}\n\nCâu hỏi: {question}"


def _persist(store: Store, notebook_id: int, question: str, answer: Answer) -> None:
    store.add_message(notebook_id, "user", question, [])
    store.add_message(notebook_id, "assistant", answer.text, answer.citations)
