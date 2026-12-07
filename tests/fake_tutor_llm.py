"""Model giả cho chế độ dạy: đọc ngữ pháp để biết đang được hỏi việc gì, trả JSON hợp lệ
bám đúng chữ trong đoạn của prompt. Không cần llama.cpp."""
import json
import re

from study_assistant.study.quiz import QUIZ_GBNF
from study_assistant.tutor import prompts

TEXTS = [
    "Ngăn xếp là cấu trúc dữ liệu vào sau ra trước, thao tác chính là push và pop ở đỉnh.",
    "Hàng đợi là cấu trúc dữ liệu vào trước ra trước, thêm ở cuối và lấy ra ở đầu hàng.",
    "Đệ quy dùng ngăn xếp lời gọi để nhớ các lời gọi hàm chưa kết thúc trong chương trình.",
]
STEMS = ["Phát biểu nào mô tả đúng", "Trong tình huống thực tế, chọn cách dùng hợp lý của",
         "Điều gì xảy ra khi áp dụng sai", "Vì sao tài liệu nhấn mạnh tính chất của",
         "So sánh với cách khác, ưu điểm chính của"]
NAMES = {0: "Ngăn xếp", 1: "Hàng đợi", 2: "Ngăn xếp lời gọi"}


def _chunk_of(prompt: str) -> str:
    match = re.search(r"Đoạn tài liệu:\n(.*?)\n\n", prompt, re.DOTALL)
    if match:
        return match.group(1)
    match = re.search(r"\[1\] (.*?)(?:\n\n\[2\]|\n\n)", prompt, re.DOTALL)
    return match.group(1) if match else ""


class FakeTutorLLM:
    def __init__(self, bad_first: int = 0, quiz_fail_after: int | None = None,
                 on_call=None):
        self.calls: list[str] = []      # tên ngữ pháp theo từng lần gọi
        self.prompts: list[str] = []    # nguyên văn prompt theo từng lần gọi
        self.quiz_fail_after = quiz_fail_after   # sau chừng này câu quiz thì trả rác
        self.on_call = on_call          # móc để test bấm Hủy giữa các lần gọi
        self.bad_first = bad_first      # số lần đầu trả rác, để thử nhánh gọi lại
        self.counter = 0

    def __call__(self, prompt: str, grammar: str | None = None) -> str:
        kind = {prompts.CONCEPT_GBNF: "concept", prompts.EXPLAIN_GBNF: "explain",
                QUIZ_GBNF: "quiz"}.get(grammar, "other")
        self.calls.append(kind)
        self.prompts.append(prompt)
        if self.on_call is not None:
            self.on_call(len(self.calls), kind)
        if kind == "quiz" and self.quiz_fail_after is not None \
                and self.calls.count("quiz") > self.quiz_fail_after:
            return "không phải JSON"
        if self.bad_first > 0:
            self.bad_first -= 1
            return "không phải JSON"
        self.counter += 1
        chunk = _chunk_of(prompt)
        index = next((i for i, text in enumerate(TEXTS) if text[:20] in chunk), 0)
        citation = TEXTS[index][:40]
        if kind == "concept":
            prereq = "Ngăn xếp" if index in (1, 2) else ""   # đoạn 1 không nhắc ngăn xếp
            return json.dumps({"citation": citation, "name": NAMES[index],
                               "summary": TEXTS[index], "prereq": prereq}, ensure_ascii=False)
        if kind == "explain":
            heard = re.search(r"cách hiểu của họ: \u201c(.*?)\u201d", prompt)
            lead = f"Chỗ bạn hiểu chưa đúng: {heard.group(1)}. " if heard else ""
            return json.dumps({"source": 1, "citation": citation,
                               "explanation": f"{lead}Giải thích: {TEXTS[index]}",
                               "example": "Giống chồng đĩa: đặt lên trên, lấy từ trên."},
                              ensure_ascii=False)
        return json.dumps({"citation": citation,
                           "question": f"{STEMS[self.counter % len(STEMS)]} {NAMES[index]} "
                                       f"(lần {self.counter})?",
                           "choices": [f"Đúng {self.counter}", f"Sai một {self.counter}",
                                       f"Sai hai {self.counter}", f"Sai ba {self.counter}"],
                           "answer": 0, "explanation": TEXTS[index]}, ensure_ascii=False)


def seed_document(conn, texts=TEXTS) -> int:
    from study_assistant.core.types import Chunk
    from study_assistant.storage import db

    nb = db.create_notebook(conn, "Cấu trúc dữ liệu")
    doc = db.add_document(conn, nb, "ctdl.pdf", "ctdl.pdf", "sha-ctdl", 3, "pdf")
    chunks = [Chunk(text=t, page_start=i + 1, page_end=i + 1, n_tokens=20)
              for i, t in enumerate(texts)]
    db.insert_chunks(conn, nb, doc, chunks, list(texts))
    db.set_document_status(conn, doc, "indexed")
    conn.commit()
    return doc


def right_choice(snapshot: dict, tutor) -> int:
    """Lựa chọn đúng của câu đang hiện (test biết đáp án, người học thì không)."""
    return tutor.questions[tutor.index]["answer"]
