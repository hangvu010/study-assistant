"""Sinh stylesheet Qt (QSS) từ token. Không viết mã màu ở chỗ nào khác.

Tên object (setObjectName) dùng làm móc: Sidebar, RightPanel, ViewTitle, Muted,
Primary, Danger, ErrorBanner, EmptyTitle, Phase, PhaseActive, Question. Đặt tên ở widget, màu nằm ở đây.
"""
from study_assistant.ui.tokens import FONT, FONT_FAMILY, SPACE, Palette


def build_qss(p: Palette) -> str:
    s, f = SPACE, FONT
    return f"""
QWidget {{ background: {p.bg}; color: {p.text}; font-family: {FONT_FAMILY};
          font-size: {f.body}pt; }}
QToolTip {{ background: {p.surface}; color: {p.text}; border: 1px solid {p.border}; }}

QFrame#Sidebar, QFrame#RightPanel {{ background: {p.sunken}; }}
QFrame#Sidebar QLabel, QFrame#RightPanel QLabel {{ background: transparent; }}
QFrame#Sidebar {{ border-right: 1px solid {p.border}; }}
QFrame#RightPanel {{ border-left: 1px solid {p.border}; }}

QLabel#SectionLabel {{ color: {p.muted}; font-size: {f.label}pt; font-weight: 600;
                      padding-top: {s.sm}px; }}
QLabel#ViewTitle {{ font-size: {f.title}pt; font-weight: 600; }}
QLabel#Muted {{ color: {p.muted}; font-size: {f.label}pt; }}
QLabel#Phase {{ color: {p.muted}; font-size: {f.label}pt; padding-bottom: {s.xs}px;
    border-bottom: 2px solid transparent; }}
QLabel#PhaseActive {{ color: {p.text}; font-size: {f.label}pt; font-weight: 600;
    padding-bottom: {s.xs}px; border-bottom: 2px solid {p.accent}; }}
QLabel#Question {{ font-size: {f.title}pt; font-weight: 600; }}
QLabel#EmptyTitle {{ font-size: {f.heading}pt; font-weight: 600; }}
QLabel#EmptyHint {{ color: {p.muted}; }}
QLabel#ErrorBanner {{ background: {p.danger_soft}; color: {p.danger};
                     border: 1px solid {p.danger}; border-radius: {s.radius}px;
                     padding: {s.sm}px {s.md}px; }}
QLabel#Summary {{ background: {p.surface}; border: 1px solid {p.border};
                 border-radius: {s.radius}px; padding: {s.lg}px; font-size: {f.title}pt; }}
QLabel#CardFace {{ background: {p.surface}; border: 1px solid {p.border};
                  border-radius: {s.radius}px; padding: {s.xl}px; font-size: {f.heading}pt; }}

QLineEdit, QTextEdit, QTextBrowser, QListWidget, QComboBox, QPlainTextEdit {{
    background: {p.surface}; color: {p.text}; border: 1px solid {p.border};
    border-radius: {s.radius}px; padding: {s.xs}px {s.sm}px;
    selection-background-color: {p.accent}; selection-color: {p.accent_text}; }}
QLineEdit:focus, QTextBrowser:focus, QListWidget:focus, QComboBox:focus {{
    border: 1px solid {p.accent}; }}
QComboBox QAbstractItemView {{ background: {p.surface}; color: {p.text};
                              selection-background-color: {p.accent_soft};
                              selection-color: {p.text}; }}
QListWidget::item {{ padding: {s.xs}px; border-radius: {s.radius}px; color: transparent; }}
QListWidget::item:selected {{ background: {p.accent_soft}; color: transparent; }}
QListWidget QLabel {{ background: transparent; color: {p.text}; }}

QPushButton, QToolButton {{ background: {p.surface}; color: {p.text};
    border: 1px solid {p.border}; border-radius: {s.radius}px;
    padding: {s.xs + 1}px {s.md}px; }}
QPushButton:hover, QToolButton:hover {{ border-color: {p.muted}; }}
QPushButton:focus, QToolButton:focus {{ border: 1px solid {p.accent}; }}
QPushButton:disabled, QToolButton:disabled {{ color: {p.muted}; background: {p.sunken}; }}
QPushButton#Primary {{ background: {p.accent}; color: {p.accent_text}; border-color: {p.accent};
                      font-weight: 600; }}
QPushButton#Primary:disabled {{ background: {p.border}; color: {p.muted}; border-color: {p.border}; }}
QPushButton#Danger {{ color: {p.danger}; }}
QPushButton#Suggestion {{ text-align: left; background: transparent;
                         border: 1px solid {p.border}; }}
QPushButton#Suggestion:hover {{ background: {p.accent_soft}; }}
QPushButton#Choice {{ text-align: left; padding: {s.sm}px {s.md}px; }}
QToolButton#Flat {{ border: none; background: transparent; padding: {s.xs}px; }}
QToolButton#Flat:hover {{ background: {p.accent_soft}; }}
QToolButton#Flat:checked {{ background: {p.accent_soft}; }}

QTabWidget::pane {{ border: none; border-top: 1px solid {p.border}; }}
QTabBar {{ background: {p.bg}; }}
QTabBar::tab {{ background: transparent; color: {p.muted}; padding: {s.sm}px {s.lg}px;
               border: none; border-bottom: 2px solid transparent; margin-right: {s.xs}px; }}
QTabBar::tab:selected {{ color: {p.text}; border-bottom: 2px solid {p.accent};
                        font-weight: 600; }}
QTabBar::tab:hover {{ color: {p.text}; }}

QSplitter::handle {{ background: {p.border}; }}
QSplitter::handle:horizontal {{ width: 1px; }}
QSplitter::handle:vertical {{ height: 1px; }}
QStatusBar {{ background: {p.sunken}; color: {p.muted}; border-top: 1px solid {p.border};
             font-size: {f.caption}pt; }}
QStatusBar QLabel {{ background: transparent; color: {p.muted}; font-size: {f.caption}pt;
                    padding: 0 {s.sm}px; }}
QProgressBar {{ background: {p.sunken}; border: none; border-radius: 2px; max-height: 4px; }}
QProgressBar::chunk {{ background: {p.accent}; border-radius: 2px; }}
QScrollBar:vertical {{ background: transparent; width: 10px; }}
QScrollBar::handle:vertical {{ background: {p.border}; border-radius: 4px; min-height: 24px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
"""
