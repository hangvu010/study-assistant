"""Nhãn máy cho mọi số đo. Không điền số của máy khác."""

from __future__ import annotations

import platform
import sys


def machine_info() -> dict[str, str]:
    return {
        "platform": platform.platform(),
        "processor": platform.processor() or platform.machine(),
        "python": sys.version.split()[0],
        "hostname": platform.node(),
    }
