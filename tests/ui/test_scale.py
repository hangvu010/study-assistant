"""Windows hay để màn hình 125% hoặc 150%. Chạy giao diện thật ở các tỉ lệ đó (offscreen)."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from study_assistant.ui import tokens
from study_assistant.ui.qss import build_qss

pytestmark = pytest.mark.ui
ROOT = Path(__file__).resolve().parents[2]


def test_font_chain_starts_with_segoe_ui_and_ends_generic():
    assert tokens.FONT_FAMILY.startswith('"Segoe UI"')
    assert tokens.FONT_FAMILY.endswith("sans-serif")
    assert '"Noto Sans"' in tokens.FONT_FAMILY


def test_qss_font_sizes_use_points_not_pixels():
    for palette in (tokens.LIGHT, tokens.DARK):
        qss = build_qss(palette)
        assert not re.search(r"font-size:\s*[\d.]+px", qss)
        assert re.search(r"font-size:\s*[\d.]+pt", qss)


@pytest.mark.parametrize("scale", ["1.25", "1.5"])
def test_window_at_windows_scale_factors(scale, tmp_path):
    env = {**os.environ, "QT_QPA_PLATFORM": "offscreen", "QT_SCALE_FACTOR": scale,
           "PYTHONIOENCODING": "cp1252"}
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "ui_scale_shots.py"), "--tag", scale,
         "--out", str(tmp_path)],
        env=env, capture_output=True, encoding="utf-8", errors="replace",
        timeout=180, check=False,
    )
    assert result.returncode == 0, result.stderr[-2000:]
    report = json.loads(result.stdout.strip().splitlines()[-1])
    assert report["dpr"] == pytest.approx(float(scale))   # không bị làm tròn về 1 hoặc 2
    assert report["policy"] == "PassThrough"
    assert report["png_width"] == round(1360 * float(scale))
    assert report["clipped"] == []                        # không nút nào bị cắt chữ
    assert len(report["shots"]) == 8
