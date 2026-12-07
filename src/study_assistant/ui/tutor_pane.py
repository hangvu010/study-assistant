"""Giao diện chế độ "Học cùng trợ lý". Chỉ vẽ snapshot do máy trạng thái gửi về.

Không chạm vào model hay CSDL: mọi lệnh đi ra bằng Signal, cửa sổ chính chuyển sang luồng nền.
"""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from study_assistant.ui.tokens import SPACE

PHASE_NAMES = (("probe", "Đo"), ("plan", "Kế hoạch"), ("teach", "Dạy"), ("practice", "Luyện"))
PAGES = ("start", "question", "plan", "done")


def _label(name: str = "", wrap: bool = True) -> QLabel:
    label = QLabel("")
    label.setWordWrap(wrap)
    if name:
        label.setObjectName(name)
    label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return label


def percent(level: float) -> str:
    return f"{round(level * 100)}%"


class TutorPane(QWidget):
    start_requested = Signal(str)          # mục tiêu (có thể rỗng)
    answer_chosen = Signal(int)            # chỉ số lựa chọn; -1 = Không biết
    resume_requested = Signal()            # tiếp tục buổi học đã lưu
    next_requested = Signal()
    plan_confirmed = Signal(list)          # id các ý người học giữ lại
    source_requested = Signal()            # mở nguồn của lời giảng ở panel phải

    def __init__(self, parent=None):
        super().__init__(parent)
        self.snapshot: dict = {"phase": "idle"}
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(SPACE.md)

        # Thanh pha: Đo · Kế hoạch · Dạy · Luyện
        bar = QHBoxLayout()
        bar.setSpacing(SPACE.lg)
        self.phase_labels: dict[str, QLabel] = {}
        for number, (key, name) in enumerate(PHASE_NAMES, start=1):
            label = QLabel(f"{number}  {name}")
            label.setObjectName("Phase")
            self.phase_labels[key] = label
            bar.addWidget(label)
        bar.addStretch(1)
        root.addLayout(bar)

        self.notice_label = _label("Muted")      # "Đã hủy...", "Đã dùng lại câu cũ..."
        self.notice_label.hide()
        root.addWidget(self.notice_label)
        self.stack = QStackedWidget()
        root.addWidget(self.stack, 1)
        self.pages: dict[str, QWidget] = {}
        self._build_start()
        self._build_question()
        self._build_plan()
        self._build_done()
        self.show_page("start")

    # ---------- dựng trang ----------

    def _page(self, name: str) -> QVBoxLayout:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACE.md)
        self.pages[name] = page
        self.stack.addWidget(page)
        return layout

    def _build_start(self) -> None:
        layout = self._page("start")
        intro = _label()
        intro.setText(
            "Trợ lý hỏi vài câu để biết bạn đã nắm gì, đưa lộ trình để bạn duyệt, rồi giảng "
            "từng ý có trích nguồn và cho luyện. Mọi câu chữ đều lấy từ tài liệu đang chọn.")
        self.goal = QLineEdit()
        self.goal.setPlaceholderText("Mục tiêu (không bắt buộc), ví dụ: hiểu ngăn xếp dùng để làm gì")
        self.goal.returnPressed.connect(lambda: self.start_requested.emit(self.goal.text()))
        self.start_hint = _label("Muted")
        self.resume_btn = QPushButton("Tiếp tục buổi học trước")
        self.resume_btn.setObjectName("Primary")
        self.resume_btn.clicked.connect(self.resume_requested.emit)
        self.resume_btn.hide()
        layout.addWidget(intro)
        layout.addWidget(self.goal)
        layout.addWidget(self.start_hint)
        layout.addWidget(self.resume_btn, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addStretch(1)

    def _build_question(self) -> None:
        layout = self._page("question")
        self.lesson_title = _label("ViewTitle")
        self.lesson = _label("Summary")
        self.source_btn = QPushButton("Xem nguồn trong tài liệu")
        self.source_btn.clicked.connect(self.source_requested.emit)
        self.step = _label("Muted")
        self.thought_label = _label("Muted")
        self.thought_label.setText(
            "Nghĩ thành lời (không bắt buộc): bạn hiểu ý này thế nào? "
            "Nếu trả lời sai, trợ lý sẽ sửa đúng chỗ bạn hiểu chưa đúng.")
        self.thought = QPlainTextEdit()
        self.thought.setPlaceholderText("Ví dụ: Tôi nghĩ ngăn xếp lấy phần tử vào đầu tiên ra trước...")
        self.thought.setFixedHeight(64)
        self.prompt = _label("Question")
        self.choice_buttons: list[QPushButton] = []
        layout.addWidget(self.lesson_title)
        layout.addWidget(self.lesson)
        layout.addWidget(self.source_btn, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(self.thought_label)
        layout.addWidget(self.thought)
        layout.addWidget(self.step)
        layout.addWidget(self.prompt)
        for index in range(4):
            button = QPushButton()
            button.setObjectName("Choice")
            button.clicked.connect(lambda _c=False, n=index: self.answer_chosen.emit(n))
            self.choice_buttons.append(button)
            layout.addWidget(button)
        row = QHBoxLayout()
        self.unknown_btn = QPushButton("Không biết")
        self.unknown_btn.clicked.connect(lambda: self.answer_chosen.emit(-1))
        self.next_btn = QPushButton("Tiếp")
        self.next_btn.setObjectName("Primary")
        self.next_btn.clicked.connect(self.next_requested.emit)
        self.next_btn.clicked.connect(self.thought.clear)   # ý mới hoặc lần giảng lại: ô trống
        row.addWidget(self.unknown_btn)
        row.addStretch(1)
        row.addWidget(self.next_btn)
        self.feedback = _label("Summary")
        layout.addWidget(self.feedback)
        layout.addLayout(row)
        layout.addStretch(1)

    def _build_plan(self) -> None:
        layout = self._page("plan")
        title = _label("ViewTitle")
        title.setText("Lộ trình đề xuất")
        hint = _label("Muted")
        hint.setText("Ý nền đứng trước. Ý bạn đã vững (từ 70%) được bỏ chọn sẵn. "
                     "Bỏ chọn ý không muốn học, rồi bấm Bắt đầu học.")
        self.plan_box = QVBoxLayout()
        self.plan_box.setSpacing(SPACE.sm)
        self.plan_checks: list[QCheckBox] = []
        self.confirm_btn = QPushButton("Bắt đầu học")
        self.confirm_btn.setObjectName("Primary")
        self.confirm_btn.clicked.connect(self._confirm)
        layout.addWidget(title)
        layout.addWidget(hint)
        layout.addLayout(self.plan_box)
        layout.addWidget(self.confirm_btn, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addStretch(1)

    def _build_done(self) -> None:
        layout = self._page("done")
        title = _label("ViewTitle")
        title.setText("Kết thúc buổi học")
        self.done_text = _label("Summary")
        self.done_hint = _label("Muted")
        self.done_hint.setText("Câu quiz và thẻ đã ôn được hẹn lại theo SM-2. "
                               "Bấm Bắt đầu buổi học để học tiếp hoặc ôn bài tới hạn.")
        layout.addWidget(title)
        layout.addWidget(self.done_text)
        layout.addWidget(self.done_hint)
        layout.addStretch(1)

    # ---------- vẽ ----------

    def show_page(self, name: str) -> None:
        self.stack.setCurrentWidget(self.pages[name])
        self.current_page = name

    def thought_text(self) -> str:
        return self.thought.toPlainText().strip()

    def reset(self, hint: str = "", resumable: bool = False) -> None:
        self.snapshot = {"phase": "idle"}
        self.start_hint.setText(hint)
        self.resume_btn.setVisible(resumable)
        self.notice_label.hide()
        self._mark_phase("idle")
        self.show_page("start")

    def _mark_phase(self, phase: str) -> None:
        for key, label in self.phase_labels.items():
            label.setObjectName("PhaseActive" if key == phase else "Phase")
            label.style().unpolish(label)
            label.style().polish(label)

    def render(self, snap: dict) -> None:
        self.snapshot = snap
        phase = snap["phase"]
        notice = snap.get("notice", "") if phase != "idle" else ""
        self.notice_label.setText(notice)
        self.notice_label.setVisible(bool(notice))
        self._mark_phase(phase)
        if phase == "idle":
            self.start_hint.setText(snap.get("notice", ""))
            self.resume_btn.hide()
            self.show_page("start")
        elif phase == "plan":
            self._render_plan(snap["plan"])
            self.show_page("plan")
        elif phase == "done":
            self._render_done(snap)
            self.show_page("done")
        else:
            self._render_question(snap)
            self.show_page("question")

    def _render_question(self, snap: dict) -> None:
        lesson = snap.get("lesson") if snap["phase"] == "teach" else None
        for widget in (self.lesson_title, self.lesson, self.source_btn):
            widget.setVisible(lesson is not None)
        asking = lesson is not None and snap.get("feedback") is None and snap.get("question")
        self.thought_label.setVisible(bool(asking))
        self.thought.setVisible(bool(asking))
        if not asking and snap.get("feedback") is None:
            self.thought.clear()        # sang ý mới thì ô trống lại
        if lesson:
            again = " (giảng lại)" if lesson.get("retry") else ""
            self.lesson_title.setText(f"{lesson['name']}{again}")
            example = f"\n\nVí dụ: {lesson['example']}" if lesson.get("example") else ""
            self.lesson.setText(f"{lesson['explanation']}{example}\n\n"
                                f"Căn cứ: \u201c{lesson['citation']}\u201d")
        question = snap.get("question")
        feedback = snap.get("feedback")
        names = {"probe": "Câu đo", "teach": "Kiểm tra hiểu", "practice": "Bài luyện"}
        if question is None:
            self.step.setText("Chưa soạn được câu kiểm tra có căn cứ cho ý này. Bấm Tiếp.")
            self.prompt.setText("")
            for button in self.choice_buttons:
                button.hide()
            self.unknown_btn.hide()
            self.feedback.hide()
            self.next_btn.setEnabled(True)
            return
        concept = f" · Ý: {question['concept']}" if question.get("concept") and \
            snap["phase"] != "practice" else ""
        self.step.setText(f"{names[snap['phase']]} {snap['step']}/{snap['total']}{concept}")
        card = question["kind"] == "card"
        self.prompt.setText(f"Thẻ: {question['text']}\nTự nhớ mặt sau rồi chấm mình."
                            if card else question["text"])
        for index, button in enumerate(self.choice_buttons):
            if index < len(question["choices"]):
                text = question["choices"][index]
                if feedback and not card and feedback.get("answer") == index:
                    text = f"✓  {text}"
                elif feedback and not card and feedback.get("chosen") == index:
                    text = f"✗  {text}"
                button.setText(text)
                button.show()
                button.setEnabled(feedback is None)
            else:
                button.hide()
        self.unknown_btn.setVisible(not card)
        self.unknown_btn.setEnabled(feedback is None)
        if feedback:
            mark = "Đúng." if feedback["correct"] else "Chưa đúng."
            if card:
                mark = "Đã chấm."
            level = f" Mức nắm vững: {percent(feedback['level'])}." \
                if feedback.get("level") is not None else ""
            self.feedback.setText(f"{mark} {feedback['text']}{level}")
            self.feedback.show()
        else:
            self.feedback.hide()
        self.next_btn.setEnabled(feedback is not None)

    def _render_plan(self, plan: list[dict]) -> None:
        for check in self.plan_checks:
            self.plan_box.removeWidget(check)
            check.deleteLater()
        self.plan_checks = []
        for item in plan:
            extra = f" · cần trước: {', '.join(item['prereqs'])}" if item.get("prereqs") else ""
            state = "đã vững" if item["mastered"] else "nắm"
            check = QCheckBox(f"{item['name']} ({state} {percent(item['level'])}){extra}")
            check.setToolTip(item.get("summary", ""))
            check.setChecked(item["selected"])
            check.setProperty("concept_id", item["id"])
            self.plan_checks.append(check)
            self.plan_box.addWidget(check)
        self.confirm_btn.setEnabled(bool(plan))

    def selected_ids(self) -> list[int]:
        return [int(c.property("concept_id")) for c in self.plan_checks if c.isChecked()]

    def _confirm(self) -> None:
        self.plan_confirmed.emit(self.selected_ids())

    def _render_done(self, snap: dict) -> None:
        lines = []
        for row in snap.get("summary", []):
            tag = "đã vững" if row["mastered"] else "cần ôn thêm"
            lines.append(f"• {row['name']}: {percent(row['level'])} ({tag})")
        self.done_text.setText("\n".join(lines) or "Chưa có ý nào.")
