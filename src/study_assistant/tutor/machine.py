"""Máy trạng thái của chế độ "Học cùng trợ lý".

    IDLE ─start→ PROBE ─(hết câu đo)→ PLAN ─confirm→ TEACH ─(hết ý)→ PRACTICE ─(hết bài)→ DONE

Code quyết định mọi bước: hỏi gì, khi nào sang pha sau, ý nào bỏ qua, mức nắm vững, lịch ôn.
Model chỉ được gọi qua complete(prompt, grammar) để viết chữ theo khuôn JSON, nên test thay
được bằng model giả. Mọi phương thức công khai trả về snapshot() là dict thuần cho giao diện.

Không có Qt ở đây: lớp này chạy trong luồng nền (TutorWorker) hoặc trực tiếp trong test.
"""
import copy
import datetime as dt
import functools
import random
from collections.abc import Callable

from study_assistant.study.brief import extract_json_object
from study_assistant.study.quiz import (
    MIN_CHUNK_CHARS,
    QUIZ_GBNF,
    _quiz_item,
    _quiz_prompt,
    sentences_of,
    shuffle_choices,
    similar,
    spread_order,
)
from study_assistant.tutor import prompts, srs, store

PHASES = ("idle", "probe", "plan", "teach", "practice", "done")
MAX_CONCEPTS = 5         # số ý tối đa mỗi buổi; model 1.7B trên CPU mất vài giây mỗi lần gọi
PROBE_MAX = 4            # số câu đo đầu buổi
PRACTICE_MAX = 6         # số bài luyện tối đa
TRIES = 2                # số lần gọi lại khi model ra JSON không hợp lệ
CARD_GRADES = ("Nhớ rõ", "Nhớ nhưng phải nghĩ lâu", "Không nhớ")

# Các trường làm nên trạng thái một buổi học. Dùng cho hoàn tác khi hủy và khôi phục khi mở lại app.
STATE_FIELDS = ("document_id", "goal", "phase", "plan", "queue", "index", "questions", "lesson",
                "feedback", "retried", "weak", "asked", "notice", "thought")
CANCEL_NOTICE = "Đã hủy. Buổi học về đúng chỗ trước khi bấm."

Complete = Callable[..., str]
Retrieve = Callable[[int, str], list[int]]   # (document_id, truy vấn) -> chunk_id theo độ liên quan


def _transaction(method):
    """Thao tác dài gọi model (start, next, confirm_plan). Hủy giữa chừng thì hoàn tác mọi thay đổi
    trong bộ nhớ và KHÔNG ghi gì xuống buổi học đã lưu; xong bình thường thì lưu lại."""
    @functools.wraps(method)
    def wrapper(self, *args, **kwargs):
        before = self._state()
        self.notice = ""
        result = method(self, *args, **kwargs)
        if self.stop():
            self._restore(before)
            self.notice = CANCEL_NOTICE
            return self.snapshot()
        self._save()
        return result
    return wrapper


class Tutor:
    def __init__(self, conn, complete: Complete, retrieve: Retrieve | None = None,
                 today: Callable[[], dt.date] = dt.date.today,
                 stop: Callable[[], bool] | None = None,
                 on_step: Callable[[str], None] | None = None,
                 lang: Callable[[], str] | str = "vi"):
        self.conn = conn
        self.complete = complete
        self.retrieve = retrieve
        self.today = today
        self.stop = stop or (lambda: False)
        self.on_step = on_step or (lambda text: None)   # báo giao diện đang làm gì
        self._lang_source = lang
        self._reset(None, "")

    def _lang(self) -> str:
        val = self._lang_source() if callable(self._lang_source) else self._lang_source
        return val if val in ("vi", "source") else "vi"

    # ---------- trạng thái ----------

    def _reset(self, document_id: int | None, goal: str) -> None:
        self.document_id = document_id
        self.goal = goal
        self.phase = "idle"
        self.concepts: list[dict] = []     # {id, name, summary, citation, chunk_id, level}
        self.questions: list[dict] = []    # hàng câu hỏi của pha hiện tại
        self.index = 0
        self.plan: list[dict] = []
        self.queue: list[int] = []         # id ý cần dạy, theo thứ tự
        self.lesson: dict | None = None    # lời giảng của ý đang dạy
        self.feedback: dict | None = None  # kết quả câu vừa trả lời, chờ người học bấm Tiếp
        self.retried: set[int] = set()     # ý đã được giảng lại một lần
        self.weak: list[int] = []
        self.asked: dict[int, list[dict]] = {}  # câu đã hỏi theo ý, để luyện lại không cần model
        self.notice = ""
        self.thought = ""                  # chữ người học "nghĩ thành lời" ở câu kiểm tra vừa rồi

    def _state(self) -> dict:
        return copy.deepcopy({name: getattr(self, name) for name in STATE_FIELDS})

    def _restore(self, state: dict) -> None:
        for name, value in state.items():
            setattr(self, name, value)

    def snapshot(self) -> dict:
        question = None
        if self.phase in ("probe", "teach", "practice") and self.index < len(self.questions):
            q = self.questions[self.index]
            question = {"kind": q["kind"], "text": q["text"], "choices": list(q["choices"]),
                        "concept": self._name(q.get("concept_id"))}
        return {
            "phase": self.phase, "goal": self.goal, "document_id": self.document_id,
            "step": self.index + 1, "total": len(self.questions),
            "question": question, "feedback": self.feedback, "lesson": self.lesson,
            "plan": [dict(item) for item in self.plan],
            "summary": self._summary() if self.phase == "done" else [],
            "notice": self.notice,
        }

    def _name(self, concept_id) -> str:
        for concept in self.concepts:
            if concept["id"] == concept_id:
                return concept["name"]
        return ""

    def _concept(self, concept_id) -> dict | None:
        return next((c for c in self.concepts if c["id"] == concept_id), None)

    def _summary(self) -> list[dict]:
        levels = {c["id"]: c["level"] for c in store.list_concepts(self.conn, self.document_id)}
        return [{"id": c["id"], "name": c["name"], "level": levels.get(c["id"], 0.0),
                 "mastered": levels.get(c["id"], 0.0) >= store.MASTERED} for c in self.concepts]

    def _save(self) -> None:
        """Ghi buổi học: pha, ý đang dạy, câu đang chờ và toàn bộ trạng thái để khôi phục."""
        if self.document_id is None:
            return
        state = {name: getattr(self, name) for name in STATE_FIELDS if name != "notice"}
        state["retried"] = sorted(self.retried)
        state["asked"] = {str(cid): items for cid, items in self.asked.items()}
        pending = None
        if self.phase in ("probe", "teach", "practice") and self.index < len(self.questions):
            pending = self.questions[self.index]
        concept = self.queue[0] if self.phase == "teach" and self.queue else None
        store.save_session(self.conn, self.document_id, self.goal, self.phase, self.plan,
                           concept, pending, state)

    def resume(self, document_id: int) -> dict:
        """Khôi phục đúng buổi học đã lưu (pha, ý, câu đang chờ). Không gọi model."""
        saved = store.load_session(self.conn, document_id)
        state = saved and saved.get("state")
        if not state or state.get("phase") not in ("probe", "plan", "teach", "practice"):
            self._reset(document_id, "")
            self.notice = "Không có buổi học nào để tiếp tục. Hãy bắt đầu buổi mới."
            return self.snapshot()
        concepts = store.list_concepts(self.conn, document_id)
        known = {c["id"] for c in concepts}
        used = set(state.get("queue", [])) | {item["id"] for item in state.get("plan", [])}
        used |= {q["concept_id"] for q in state.get("questions", [])
                 if q.get("concept_id") is not None}
        if not concepts or not used <= known:
            self._reset(document_id, "")
            self.notice = "Buổi học cũ không còn khớp với tài liệu. Hãy bắt đầu buổi mới."
            return self.snapshot()
        self._reset(document_id, state.get("goal", ""))
        self.concepts = concepts
        for name in STATE_FIELDS:
            if name in state and name not in ("document_id", "notice"):
                setattr(self, name, state[name])
        self.retried = set(self.retried)
        self.asked = {int(cid): items for cid, items in self.asked.items()}
        snap = self.snapshot()
        snap["resumed"] = True
        return snap

    # ---------- gọi model ----------

    def _call(self, prompt: str, grammar: str, parse, label: str = ""):
        if label:
            self.on_step(label)
        for _ in range(TRIES):
            if self.stop():
                return None
            result = parse(self.complete(prompt, grammar=grammar))
            if result is not None:
                return result
        return None

    def _chunks(self) -> list[tuple[int, str]]:
        rows = self.conn.execute(
            "SELECT id, text FROM chunks WHERE document_id = ? ORDER BY ord",
            (self.document_id,)).fetchall()
        return [(row[0], row[1]) for row in rows]

    def _ranked_chunks(self, query: str, limit: int | None = None) -> list[tuple[int, str]]:
        """Các đoạn của tài liệu, đoạn liên quan tới truy vấn lên đầu (nếu có bộ truy hồi)."""
        chunks = [c for c in self._chunks() if len(c[1].strip()) >= MIN_CHUNK_CHARS] \
            or self._chunks()
        if self.retrieve is not None and query.strip():
            own = {cid for cid, _ in chunks}
            ranked = [cid for cid in self.retrieve(self.document_id, query) if cid in own]
            texts = dict(chunks)
            head = [(cid, texts[cid]) for cid in dict.fromkeys(ranked)]
            chunks = head + [c for c in chunks if c[0] not in set(ranked)]
        return chunks[:limit] if limit else chunks

    def _question(self, chunk: str, focus: str, avoid: list[str]) -> dict | None:
        lang = self._lang()

        def parse(raw):
            item = _quiz_item(extract_json_object(raw), [chunk], lang=lang)
            if item is None or any(similar(item["question"], old) for old in avoid):
                return None
            return shuffle_choices(item)
        return self._call(_quiz_prompt(chunk, avoid, focus, lang=lang), QUIZ_GBNF, parse,
                          "Đang soạn câu hỏi")

    # ---------- Đo ----------

    @_transaction
    def start(self, document_id: int, goal: str = "") -> dict:
        self._reset(document_id, goal.strip())
        chunks = self._ranked_chunks(self.goal)
        if not chunks:
            self.notice = "Tài liệu chưa có đoạn nào. Hãy nạp lại tài liệu."
            return self.snapshot()
        texts = dict(chunks)
        self.concepts = store.list_concepts(self.conn, document_id)
        if not self.concepts:
            self.concepts = self._extract(chunks)
        if not self.concepts:
            self.notice = "Mô hình chưa rút được ý nào có căn cứ trong tài liệu. Hãy thử lại."
            return self.snapshot()
        avoid: list[str] = []
        for concept in self._probe_targets():
            if self.stop():
                break
            chunk = texts.get(concept["chunk_id"]) or chunks[0][1]
            focus = f"{concept['name']} — {concept['summary']}. Căn cứ: {concept['citation']}"
            item = self._question(chunk, focus, avoid)
            if item is not None:
                avoid.append(item["question"])
                self.questions.append(self._quiz_entry(item, concept["id"]))
        self.phase = "probe" if self.questions else "plan"
        if self.phase == "plan":
            self._build_plan()
        return self.snapshot()

    def _extract(self, chunks: list[tuple[int, str]]) -> list[dict]:
        found: list[dict] = []
        tried = 0
        order = spread_order(len(chunks), MAX_CONCEPTS) if not self.goal else range(len(chunks))
        for index in order:
            if len(found) >= MAX_CONCEPTS or tried >= MAX_CONCEPTS + 3 or self.stop():
                break
            chunk_id, text = chunks[index]
            tried += 1
            known = [c["name"] for c in found]
            lang = self._lang()
            concept = self._call(prompts.concept_prompt(text, self.goal, known, lang=lang),
                                 prompts.CONCEPT_GBNF,
                                 lambda raw, t=text, l=lang: prompts.parse_concept(raw, t, lang=l),
                                 f"Đang rút ý chính ({len(found) + 1}/{MAX_CONCEPTS})")
            if concept is None or any(similar(concept["name"], k, 0.6) for k in known):
                continue
            # Tiền đề chỉ giữ khi đoạn của ý này thật sự nhắc tên ý kia. Đo 07/12 có mục tiêu:
            # model gán ý đầu tiên làm tiền đề cho mọi ý, kể cả ý không liên quan.
            concept["prereqs"] = [pre for pre in concept["prereqs"]
                                  if pre.casefold() in text.casefold()]
            found.append({**concept, "chunk_id": chunk_id})
        if not found or self.stop():      # hủy giữa chừng: không lưu danh sách ý dở dang
            return []
        store.save_concepts(self.conn, self.document_id, found)
        return store.list_concepts(self.conn, self.document_id)

    def _probe_targets(self) -> list[dict]:
        # Ưu tiên ý chưa vững; buổi đầu thì mọi ý đều 0.
        ranked = sorted(self.concepts, key=lambda c: c["level"])
        return ranked[:PROBE_MAX]

    @staticmethod
    def _quiz_entry(item: dict, concept_id, srs_id=None) -> dict:
        return {"kind": "quiz", "text": item["question"], "choices": item["choices"],
                "answer": item["answer"], "explanation": item["explanation"],
                "citation": item["citation"], "concept_id": concept_id, "srs_id": srs_id,
                "item": item}

    # ---------- Trả lời (dùng chung cho Đo, Dạy, Luyện) ----------

    def answer(self, choice: int | None, thought: str = "") -> dict:
        """choice: chỉ số lựa chọn; None nghĩa là "Không biết". Với thẻ: chỉ số trong CARD_GRADES.
        thought: chữ người học "nghĩ thành lời" ở pha Dạy; chỉ dùng nếu phải giảng lại."""
        if self.feedback is not None or self.index >= len(self.questions):
            return self.snapshot()
        q = self.questions[self.index]
        if q["kind"] == "card":
            grade = 2 if choice is None else int(choice)
            correct = grade < 2
            quality = srs.quality(correct, hard=grade == 1)
            text = f"Mặt sau: {q['back']}"
        else:
            correct = choice is not None and int(choice) == q["answer"]
            quality = srs.quality(correct, unknown=choice is None)
            text = q["explanation"]
        level = None
        if q.get("concept_id") is not None:
            level = store.record_answer(self.conn, q["concept_id"], correct)
            for concept in self.concepts:
                if concept["id"] == q["concept_id"]:
                    concept["level"] = level
        if q.get("srs_id") is not None:
            state = srs.review(q["review"], quality, self.today())
            store.save_review(self.conn, q["srs_id"], state)
            text += f" (Ôn lại sau {state.interval} ngày.)"
        if q["kind"] == "quiz" and q.get("concept_id") is not None and q.get("srs_id") is None:
            self.asked.setdefault(q["concept_id"], []).append(q)
        if not correct and q.get("concept_id") is not None and q["concept_id"] not in self.weak:
            self.weak.append(q["concept_id"])
        self.thought = prompts.clean_thought(thought) if self.phase == "teach" else ""
        self.feedback = {"correct": correct, "answer": q.get("answer"), "chosen": choice,
                         "text": text, "citation": q.get("citation", ""), "level": level}
        self._save()
        return self.snapshot()

    @_transaction
    def next(self) -> dict:
        """Người học bấm Tiếp sau khi xem kết quả."""
        if self.feedback is None and self.phase in ("probe", "teach", "practice") \
                and self.index < len(self.questions):
            return self.snapshot()      # phải trả lời trước
        last_ok = bool(self.feedback and self.feedback["correct"])
        chosen = ""
        if self.feedback and not last_ok and self.feedback.get("chosen") is not None \
                and self.index < len(self.questions):
            choices = self.questions[self.index]["choices"]
            if 0 <= self.feedback["chosen"] < len(choices):
                chosen = choices[self.feedback["chosen"]]
        self.feedback = None
        self.index += 1
        if self.phase == "probe" and self.index >= len(self.questions):
            self._build_plan()
            self.phase = "plan"
        elif self.phase == "teach":
            self._advance_teach(last_ok, chosen)
        elif self.phase == "practice" and self.index >= len(self.questions):
            self.phase = "done"
        return self.snapshot()

    # ---------- Kế hoạch ----------

    def _build_plan(self) -> None:
        """Thứ tự học: ý tiền đề trước (sắp xếp tô-pô theo concept_edges), giữ thứ tự tài liệu."""
        ids = [c["id"] for c in self.concepts]
        before = {cid: set() for cid in ids}
        for src, dst in store.edges(self.conn, self.document_id):
            if src in before and dst in before:
                before[dst].add(src)
        ordered: list[int] = []
        while len(ordered) < len(ids):
            ready = [cid for cid in ids if cid not in ordered and before[cid] <= set(ordered)]
            if not ready:                     # có vòng: lấy ý kế tiếp theo thứ tự tài liệu
                ready = [cid for cid in ids if cid not in ordered]
            ordered.append(ready[0])
        self.plan = []
        for cid in ordered:
            concept = self._concept(cid)
            mastered = concept["level"] >= store.MASTERED
            self.plan.append({"id": cid, "name": concept["name"], "summary": concept["summary"],
                              "level": concept["level"], "mastered": mastered,
                              "selected": not mastered,
                              "prereqs": [self._name(s) for s in before[cid]]})
        self.questions, self.index = [], 0

    @_transaction
    def confirm_plan(self, selected_ids: list[int] | None = None) -> dict:
        if self.phase != "plan":
            return self.snapshot()
        chosen = set(selected_ids) if selected_ids is not None else \
            {item["id"] for item in self.plan if item["selected"]}
        for item in self.plan:
            item["selected"] = item["id"] in chosen
        self.queue = [item["id"] for item in self.plan if item["selected"]]
        self.phase = "teach"
        self.questions, self.index = [], 0
        self._teach_next()
        return self.snapshot()

    # ---------- Dạy ----------

    def _teach_next(self) -> None:
        while self.queue and not self.stop():
            cid = self.queue[0]
            if self._prepare_lesson(cid):
                return
            self.queue.pop(0)                 # không giảng được có căn cứ: bỏ qua, nói rõ
            self.notice = f"Chưa giảng được ý \"{self._name(cid)}\" có căn cứ, đã bỏ qua."
        self._start_practice()

    def _prepare_lesson(self, cid: int, previous: str = "", thought: str = "",
                        chosen: str = "") -> bool:
        concept = self._concept(cid)
        ranked = self._ranked_chunks(f"{concept['name']}. {concept['summary']}")
        own = [c for c in ranked if c[0] == concept["chunk_id"]]
        picked = (own + [c for c in ranked if c[0] != concept["chunk_id"]])[:2]
        if not picked:
            return False
        texts = [text for _, text in picked]
        lang = self._lang()
        lesson = self._call(prompts.explain_prompt(concept["name"], concept["summary"], texts,
                                                   previous, thought, chosen, lang=lang),
                            prompts.EXPLAIN_GBNF,
                            lambda raw, l=lang: prompts.parse_explain(raw, texts, lang=l),
                            f"Đang soạn lời giảng: {concept['name']}")
        if lesson is None:
            return False
        source_id = picked[lesson["source"] - 1][0]
        avoid = [q["text"] for q in self.questions]
        check_focus = (
            f"{concept['name']}: {lesson['explanation'][:180]}. Căn cứ: {lesson['citation']}"
        )
        check = self._question(texts[lesson["source"] - 1], check_focus, avoid) \
            or self._question(texts[0], f"{concept['name']} — {concept['citation']}", avoid)
        self.lesson = {"concept_id": cid, "name": concept["name"], "explanation":
                       lesson["explanation"], "example": lesson["example"],
                       "citation": lesson["citation"], "chunk_ids": [source_id],
                       "retry": bool(previous), "targeted": bool(thought or chosen)}
        self.questions = [self._quiz_entry(check, cid)] if check else []
        self.index = 0
        return True

    def _advance_teach(self, last_ok: bool, chosen: str = "") -> None:
        cid = self.queue[0] if self.queue else None
        thought, self.thought = self.thought, ""
        if cid is not None and not last_ok and cid not in self.retried:
            self.retried.add(cid)            # sai lần đầu: giảng lại một lần, nhắm vào chỗ hiểu sai
            previous = self.lesson["explanation"] if self.lesson else ""
            if self._prepare_lesson(cid, previous, thought, chosen):
                return
        if self.queue:
            self.queue.pop(0)
        self.lesson = None
        self._teach_next()

    # ---------- Luyện ----------

    def _srs_entry(self, due: dict) -> dict:
        item = due["item"]
        if due["kind"] == "quiz":
            entry = self._quiz_entry(item, due["concept_id"], due["srs_id"])
        else:
            entry = {"kind": "card", "text": item["front"], "back": item["back"],
                     "choices": list(CARD_GRADES), "citation": item.get("citation", ""),
                     "concept_id": due["concept_id"], "srs_id": due["srs_id"]}
        entry["review"] = due["review"]
        return entry

    def _add_weak_items(self, items: list[dict], weak_ids: list[int],
                        texts: dict[int, str]) -> int:
        reused = 0
        for cid in weak_ids:
            if len(items) >= PRACTICE_MAX:
                break
            concept = self._concept(cid)
            chunk = texts.get(concept["chunk_id"]) if concept else None
            previous = [q["text"] for q in self.asked.get(cid, [])]
            item = None
            if chunk:
                sentences = sentences_of(chunk)
                focus = sentences[len(previous) % len(sentences)] if sentences \
                    else concept["citation"]
                item = self._question(chunk, focus, previous + [e["text"] for e in items])
            if item is not None:
                entry = self._quiz_entry(item, cid)
                entry["fresh"] = True
                items.append(entry)
            elif self.asked.get(cid):
                items.append({**rotate_choices(self.asked[cid][-1]), "fresh": False})
                reused += 1
        return reused

    def _start_practice(self) -> None:
        self.phase = "practice"
        self.lesson = None
        today = self.today()
        store.sync_srs(self.conn, self.document_id, today)
        selected_ids = {item["id"] for item in self.plan if item.get("selected")}
        due_rows = store.due_items(self.conn, self.document_id, today, limit=PRACTICE_MAX)
        items: list[dict] = []
        rng = random.Random(len(self.weak))
        texts = dict(self._chunks())
        if selected_ids:
            # Buổi học có chọn ý: ưu tiên luyện các ý yếu vừa học, rồi mới bổ sung SRS thuộc
            # đúng các ý đã chọn để quiz/thẻ cũ không đẩy ý vừa học ra ngoài.
            ordered_weak = [cid for cid in self.weak if cid in selected_ids] + [
                cid for cid in self.weak if cid not in selected_ids
            ]
            reused = self._add_weak_items(items, ordered_weak, texts)
            for due in due_rows:
                if len(items) >= PRACTICE_MAX:
                    break
                if due["concept_id"] in selected_ids:
                    items.append(self._srs_entry(due))
        else:
            # Người học bỏ trống kế hoạch để ôn bài cũ: lấy SRS tới hạn rồi đến ý yếu.
            for due in due_rows:
                items.append(self._srs_entry(due))
            reused = self._add_weak_items(items, self.weak, texts)
        if reused:
            self.notice = (f"Model chưa soạn được câu mới cho {reused} ý, đã dùng lại câu cũ "
                           "với lựa chọn đảo vị trí.")
        rng.shuffle(items)
        self.questions, self.index = items, 0
        if not items:
            self.phase = "done"


def rotate_choices(entry: dict) -> dict:
    """Câu cũ, lựa chọn dịch đi một vị trí: đáp án đúng không còn nằm chỗ người học đã thấy."""
    choices = entry["choices"][1:] + entry["choices"][:1]
    return {**entry, "choices": choices, "answer": (entry["answer"] - 1) % len(choices)}
