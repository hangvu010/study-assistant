"""Token thiết kế: màu, cỡ chữ, khoảng cách. Mọi QSS và màu vẽ tay đều lấy từ đây.

VÌ SAO gom về một chỗ: đổi một màu là cả app đổi theo, sáng và tối luôn khớp nhau.
Hướng: giấy ấm, chữ mực, một màu nhấn xanh rêu đậm, vàng chỉ dùng cho đoạn được tô.
Không gradient, không bóng đổ, góc bo nhỏ.
"""
from dataclasses import dataclass, fields


@dataclass(frozen=True)
class Palette:
    name: str
    bg: str           # nền cửa sổ
    surface: str      # nền ô nhập, danh sách, khung đọc
    sunken: str       # thanh bên, thanh trạng thái
    border: str
    text: str
    muted: str        # chữ phụ, chú thích
    accent: str       # nút chính, tab đang chọn
    accent_text: str  # chữ trên nền accent
    accent_soft: str  # nền dòng đang chọn
    danger: str
    danger_soft: str
    highlight: str    # màu tô đoạn trích
    user_turn: str    # nền câu hỏi của người dùng trong khung chat


LIGHT = Palette(
    name="light", bg="#f7f4ef", surface="#fffdf8", sunken="#efe9df", border="#ddd5c8",
    text="#1c1917", muted="#6b6359", accent="#2f5d50", accent_text="#ffffff",
    accent_soft="#e1ebe5", danger="#a3352b", danger_soft="#f6e3df", highlight="#f4d35e",
    user_turn="#ebe4d8",
)

DARK = Palette(
    name="dark", bg="#1c1917", surface="#24201d", sunken="#171412", border="#3a342f",
    text="#f5f5f4", muted="#a8a29e", accent="#8fbfa9", accent_text="#14201b",
    accent_soft="#263530", danger="#e08a7e", danger_soft="#3a2420", highlight="#b8962e",
    user_turn="#2c2723",
)

PALETTES = {"light": LIGHT, "dark": DARK}

# Segoe UI có sẵn trên Windows 11 và đủ dấu tiếng Việt. Máy không có thì Qt thử lần lượt các
# font sau (Linux: Noto Sans hoặc DejaVu Sans), cuối cùng là font không chân mặc định của hệ thống.
FONT_FAMILY = ('"Segoe UI", "Noto Sans", "Roboto", "Helvetica Neue", "Arial", "DejaVu Sans", '
               "sans-serif")


@dataclass(frozen=True)
class FontScale:
    """Cỡ chữ tính bằng pt (điểm). Qt đổi pt theo tỉ lệ màn hình của Windows (125%, 150%),
    nên chữ lớn lên cùng icon và ô nhập. Cỡ px thì dễ lệch so với phần còn lại."""
    caption: float = 8.5   # thanh trạng thái, chú thích
    label: float = 9       # tiêu đề nhóm nhỏ, nút phụ
    body: float = 10       # chữ thường
    title: float = 11.5    # tiêu đề khung
    heading: float = 14    # tiêu đề trạng thái trống


@dataclass(frozen=True)
class Spacing:
    xs: int = 4
    sm: int = 8
    md: int = 12
    lg: int = 16
    xl: int = 24
    radius: int = 4


FONT = FontScale()
SPACE = Spacing()


def palette(name: str) -> Palette:
    return PALETTES["dark" if name == "dark" else "light"]


def as_dict(p: Palette) -> dict[str, str]:
    return {f.name: getattr(p, f.name) for f in fields(p)}
