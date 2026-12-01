"""Báo môi trường chạy: Python, gói, driver GPU và VRAM trống.

Số liệu GPU chỉ in khi nvidia-smi trả về. Không có lệnh thì ghi là không đo được,
không điền cấu hình của máy mục tiêu.
"""

from __future__ import annotations

import importlib.util
import shutil
import subprocess
import sys

from study_assistant.machine import machine_info

_PACKAGES = (
    "PySide6",
    "pymupdf",
    "docx",
    "pptx",
    "faiss",
    "underthesea",
    "llama_cpp",
    "sentence_transformers",
)


def _installed(name: str) -> bool:
    return importlib.util.find_spec(name) is not None


def query_gpu(runner=None) -> dict:
    """Đọc driver và VRAM trống. `runner` nhận một list argv và trả (returncode, stdout, stderr)."""
    if runner is None:
        if shutil.which("nvidia-smi") is None:
            return {
                "available": False,
                "driver": None,
                "gpus": [],
                "note": "Không tìm thấy nvidia-smi. Không đo driver hay VRAM.",
            }
        runner = _subprocess_runner
    try:
        code, stdout, stderr = runner(
            [
                "nvidia-smi",
                "--query-gpu=name,driver_version,memory.free,memory.total",
                "--format=csv,noheader,nounits",
            ]
        )
    except FileNotFoundError:
        return {
            "available": False,
            "driver": None,
            "gpus": [],
            "note": "Không tìm thấy nvidia-smi. Không đo driver hay VRAM.",
        }
    if code != 0:
        return {
            "available": False,
            "driver": None,
            "gpus": [],
            "note": f"nvidia-smi lỗi, không lấy được VRAM. {stderr.strip()}".strip(),
        }
    gpus = _parse_gpu_csv(stdout)
    if not gpus:
        return {
            "available": False,
            "driver": None,
            "gpus": [],
            "note": "nvidia-smi không in GPU nào.",
        }
    return {
        "available": True,
        "driver": gpus[0]["driver"],
        "gpus": gpus,
        "note": "",
    }


def _subprocess_runner(argv: list[str]) -> tuple[int, str, str]:
    completed = subprocess.run(argv, capture_output=True, text=True, check=False)
    return completed.returncode, completed.stdout, completed.stderr


def _parse_gpu_csv(stdout: str) -> list[dict]:
    import csv
    from io import StringIO

    gpus = []
    for row in csv.reader(StringIO(stdout)):
        cells = [cell.strip() for cell in row]
        if len(cells) < 4:
            continue
        name, driver, free_raw, total_raw = cells[0], cells[1], cells[2], cells[3]
        gpus.append(
            {
                "name": name,
                "driver": driver,
                "free_vram_mib": _mib(free_raw),
                "total_vram_mib": _mib(total_raw),
            }
        )
    return gpus


def _mib(raw: str) -> int | None:
    try:
        return int(float(raw))
    except ValueError:
        return None


def collect_report(runner=None) -> dict:
    info = machine_info()
    gpu = query_gpu(runner)
    packages = {name: _installed(name) for name in _PACKAGES}
    return {"machine": info, "python": sys.version.split()[0], "packages": packages, "gpu": gpu}


def format_report(report: dict) -> str:
    lines = [
        f"Python: {report['python']}",
        f"Máy: {report['machine']['platform']}",
        f"Bộ xử lý: {report['machine']['processor']}",
        f"Tên máy: {report['machine']['hostname']}",
        "Gói:",
    ]
    for name, present in report["packages"].items():
        lines.append(f"  - {name}: {'có' if present else 'chưa cài'}")
    gpu = report["gpu"]
    if not gpu["available"]:
        lines.append(f"GPU: {gpu['note']}")
        lines.append("Driver: không đo được")
        lines.append("VRAM trống: không đo được")
        return "\n".join(lines)
    lines.append(f"Driver: {gpu['driver']}")
    for item in gpu["gpus"]:
        lines.append(
            f"GPU: {item['name']} — VRAM trống {item['free_vram_mib']} MiB / {item['total_vram_mib']} MiB"
        )
    return "\n".join(lines)


def main() -> int:
    report = collect_report()
    print(format_report(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
