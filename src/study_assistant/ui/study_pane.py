"""Quiz chấm điểm và thẻ lật. Dữ liệu đã được kiểm trước khi đưa vào đây."""
from PySide6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget


class StudyPane(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.prompt = QLabel("")
        self.prompt.setWordWrap(True)
        self.choice_buttons = []
        self.explain = QLabel("")
        self.explain.setWordWrap(True)
        self.score_label = QLabel("")
        self.score_label.setWordWrap(True)
        self.next_btn = QPushButton("Câu sau")
        self.next_btn.hide()
        self.card_label = QLabel("")
        self.card_label.setWordWrap(True)
        self.flip_btn = QPushButton("Lật thẻ")
        self.flip_btn.hide()
        self.card_next_btn = QPushButton("Thẻ sau")
        self.card_next_btn.hide()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.score_label)
        layout.addWidget(self.prompt)
        for index in range(4):
            button = QPushButton()
            button.hide()
            button.clicked.connect(lambda _checked=False, n=index: self._pick(n))
            self.choice_buttons.append(button)
            layout.addWidget(button)
        layout.addWidget(self.explain)
        layout.addWidget(self.next_btn)
        layout.addWidget(self.card_label)
        layout.addWidget(self.flip_btn)
        layout.addWidget(self.card_next_btn)
        self.next_btn.clicked.connect(self._next_question)
        self.flip_btn.clicked.connect(self._flip)
        self.card_next_btn.clicked.connect(self._next_card)
        self._items: list[dict] = []
        self._index = 0
        self._score = 0
        self._answered = False
        self._cards: list[dict] = []
        self._card_index = 0
        self._showing_back = False

    def show_quiz(self, items: list[dict]) -> None:
        self._hide_cards()
        self._items = list(items)
        self._index = 0
        self._score = 0
        self._answered = False
        self._render_question()

    def show_cards(self, cards: list[dict]) -> None:
        self._hide_quiz()
        self._cards = list(cards)
        self._card_index = 0
        self._showing_back = False
        self._render_card()

    def _render_question(self) -> None:
        if not self._items:
            self.score_label.setText("Không có câu nào bám tài liệu.")
            return
        item = self._items[self._index]
        self.prompt.setText(item["question"])
        for index, button in enumerate(self.choice_buttons):
            button.setText(item["choices"][index])
            button.show()
            button.setEnabled(True)
        self.explain.setText("")
        self.next_btn.hide()
        self.score_label.setText(f"Điểm {self._score}/{len(self._items)}")

    def _pick(self, index: int) -> None:
        if not self._items or self._answered:
            return
        self._answered = True
        item = self._items[self._index]
        correct = item["answer"] == index
        if correct:
            self._score += 1
        mark = "Đúng." if correct else "Sai."
        self.explain.setText(f"{mark} {item['explanation']}")
        self.score_label.setText(f"Điểm {self._score}/{len(self._items)}")
        for button in self.choice_buttons:
            button.setEnabled(False)
        if self._index + 1 < len(self._items):
            self.next_btn.show()

    def _next_question(self) -> None:
        self._index += 1
        self._answered = False
        self._render_question()

    def _render_card(self) -> None:
        if not self._cards:
            self.card_label.setText("Không có thẻ nào bám tài liệu.")
            return
        card = self._cards[self._card_index]
        self._showing_back = False
        self.card_label.setText(card["front"])
        self.flip_btn.show()
        self.flip_btn.setText("Lật thẻ")
        if self._card_index + 1 < len(self._cards):
            self.card_next_btn.show()
        else:
            self.card_next_btn.hide()

    def _flip(self) -> None:
        if not self._cards:
            return
        card = self._cards[self._card_index]
        self._showing_back = not self._showing_back
        self.card_label.setText(card["back"] if self._showing_back else card["front"])

    def _next_card(self) -> None:
        self._card_index += 1
        self._render_card()

    def _hide_quiz(self) -> None:
        self.prompt.setText("")
        self.explain.setText("")
        self.score_label.setText("")
        self.next_btn.hide()
        for button in self.choice_buttons:
            button.hide()

    def _hide_cards(self) -> None:
        self.card_label.setText("")
        self.flip_btn.hide()
        self.card_next_btn.hide()
