"""Icon SVG lấy từ Lucide (giấy phép ISC, xem icons/LICENSE-lucide.txt), tô theo màu token.

File SVG vẽ bằng `currentColor`. Ta thay chuỗi đó bằng mã màu rồi vẽ ra QIcon,
nên icon tự đổi màu khi đổi sáng/tối mà không cần hai bộ file.
"""
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QByteArray, QSize, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

ICON_DIR = Path(__file__).parent / "icons"


def available() -> list[str]:
    return sorted(p.stem for p in ICON_DIR.glob("*.svg"))


@lru_cache(maxsize=256)
def _svg(name: str, color: str) -> bytes:
    raw = (ICON_DIR / f"{name}.svg").read_text(encoding="utf-8")
    return raw.replace("currentColor", color).encode("utf-8")


def icon(name: str, color: str, size: int = 16) -> QIcon:
    renderer = QSvgRenderer(QByteArray(_svg(name, color)))
    result = QIcon()
    for scale in (1, 2):  # 2x cho màn hình độ phân giải cao
        pixmap = QPixmap(QSize(size * scale, size * scale))
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        renderer.render(painter)
        painter.end()
        pixmap.setDevicePixelRatio(scale)
        result.addPixmap(pixmap)
    return result
