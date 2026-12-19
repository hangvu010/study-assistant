"""Kiểm tra trích dẫn trong câu trả lời của LLM, và nhận biết câu từ chối.

VÌ SAO phải kiểm tra: model nhỏ đôi khi bịa ra [7] trong khi chỉ có 5 nguồn.
Ta chỉ giữ những [k] có thật trong danh sách nguồn; số trang hiển thị lấy từ
dữ liệu của đoạn (metadata), KHÔNG lấy từ chữ LLM viết.
"""
import re

from study_assistant import config
from study_assistant.core.types import Answer, Source

# Bắt được: [1]  [Nguồn 2]  [1, 3]  [nguồn 1; nguồn 2]
MARKER_RE = re.compile(r"\[\s*((?:nguồn\s*)?\d+(?:\s*[,;]\s*(?:nguồn\s*)?\d+)*)\s*\]", re.IGNORECASE)
THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL)


_CONTRAST_CUES = ("nhưng", "tuy nhiên", "mặc dù", "however")


def is_refusal(text: str) -> bool:
    return "không tìm thấy thông tin" in text.lower()


def _is_pure_refusal(text: str) -> bool:
    plain = " ".join(MARKER_RE.sub("", text).split()).strip()
    if not is_refusal(plain) or len(plain) > 140:
        return False
    lowered = plain.casefold()
    if any(cue in lowered for cue in _CONTRAST_CUES):
        return False
    sentences = [s for s in re.split(r"[.!?]+\s*", plain) if s.strip()]
    return len(sentences) <= 1


def validate(raw_answer: str, sources: list[Source]) -> Answer:
    by_marker = {s.marker: s for s in sources}
    valid: list[Source] = []
    invalid: list[int] = []

    def replace(match: re.Match) -> str:
        numbers = [int(n) for n in re.findall(r"\d+", match.group(1))]
        kept = []
        for n in numbers:
            if n in by_marker:
                kept.append(n)
                if by_marker[n] not in valid:
                    valid.append(by_marker[n])
            elif n not in invalid:
                invalid.append(n)
        # Xoá số bịa khỏi câu trả lời để người dùng không thấy trích dẫn ma.
        return "[" + ", ".join(map(str, kept)) + "]" if kept else ""

    text = THINK_RE.sub("", raw_answer).strip()
    text = MARKER_RE.sub(replace, text).strip()
    refused = (is_refusal(text) and not valid) or _is_pure_refusal(text)
    if refused:
        text = config.REFUSAL_TEXT
    answer = Answer(text=text, citations=[] if refused else valid,
                    invalid_markers=invalid, refused=refused)
    if not refused and not valid:
        answer.stats["warning"] = "Câu trả lời chưa được dẫn nguồn."
    return answer
