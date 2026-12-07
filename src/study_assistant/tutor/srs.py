"""Lặp lại ngắt quãng theo SM-2 (thuật toán của SuperMemo 2, Wozniak 1990).

VÌ SAO SM-2 thay vì Leitner: Leitner chỉ có vài hộp cố định, mọi thẻ trong một hộp ôn cùng nhịp.
SM-2 giữ cho mỗi thẻ một "hệ số dễ" riêng, nên thẻ khó được ôn dày hơn thẻ dễ. Công thức chỉ vài dòng,
giải thích được khi bảo vệ, và là nền của Anki.

Điểm q từ 0 đến 5. App đổi kết quả thành q: trả lời đúng = 5, đúng nhưng chọn "Khó" = 3,
sai = 1, "Không biết" = 0.
"""
import datetime as dt
from dataclasses import dataclass

MIN_EASE = 1.3


@dataclass
class Review:
    ease: float = 2.5      # hệ số dễ
    interval: int = 0      # số ngày tới lần ôn sau
    reps: int = 0          # số lần nhớ đúng liên tiếp
    due: dt.date | None = None


def quality(correct: bool, hard: bool = False, unknown: bool = False) -> int:
    if unknown:
        return 0
    if not correct:
        return 1
    return 3 if hard else 5


def review(state: Review, q: int, today: dt.date) -> Review:
    """Một lần ôn. q < 3 coi như quên: học lại từ đầu, ôn lại ngày mai."""
    if not 0 <= q <= 5:
        raise ValueError("q phải từ 0 đến 5")
    ease = max(MIN_EASE, state.ease + 0.1 - (5 - q) * (0.08 + (5 - q) * 0.02))
    if q < 3:
        reps, interval = 0, 1
    else:
        reps = state.reps + 1
        if reps == 1:
            interval = 1
        elif reps == 2:
            interval = 6
        else:
            interval = round(state.interval * ease)
    return Review(ease=round(ease, 2), interval=interval, reps=reps,
                  due=today + dt.timedelta(days=interval))
