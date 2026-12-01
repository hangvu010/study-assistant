"""Kiểm tra máy đã đủ điều kiện chạy app chưa. Chạy:  python scripts/check_env.py

In ra từng mục OK / LỖI để biết thiếu gì, thay vì đợi app báo lỗi khó hiểu.
Kèm driver GPU và VRAM trống nếu máy có nvidia-smi. Không có lệnh thì ghi rõ
là không đo được, không điền cấu hình của máy khác.
"""
import importlib
import platform
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from study_assistant import config


def check(name: str, fn) -> bool:
    try:
        detail = fn()
        print(f"[OK]   {name}: {detail}")
        return True
    except Exception as exc:  # noqa: BLE001 - cố ý bắt mọi lỗi để in ra rồi kiểm tra tiếp
        print(f"[LỖI]  {name}: {exc}")
        return False


def python_version():
    if sys.version_info[:2] != (3, 12):
        raise RuntimeError(f"cần Python 3.12, đang là {platform.python_version()}")
    return platform.python_version()


def fts5():
    c = sqlite3.connect(":memory:")
    c.execute("CREATE VIRTUAL TABLE t USING fts5(x, tokenize=\"unicode61 remove_diacritics 0 tokenchars '_'\")")
    c.executemany("INSERT INTO t VALUES (?)", [("ma",), ("mà",)])
    n = c.execute("SELECT count(*) FROM t WHERE t MATCH '\"mà\"'").fetchone()[0]
    if n != 1:
        raise RuntimeError("FTS5 không phân biệt dấu")
    return f"SQLite {sqlite3.sqlite_version}, phân biệt dấu đúng"


def module(name):
    return lambda: getattr(importlib.import_module(name), "__version__", "đã cài")


def llama_backend():
    import llama_cpp
    gpu = llama_cpp.llama_supports_gpu_offload()
    return f"{llama_cpp.__version__}, hỗ trợ GPU: {'có' if gpu else 'KHÔNG (bản CPU)'}"


def gpu_report(runner=None) -> str:
    """Driver và VRAM trống. runner(argv) -> (mã thoát, stdout, stderr), để test không cần GPU."""
    if runner is None and shutil.which("nvidia-smi") is None:
        return "không có nvidia-smi, không đo được driver hay VRAM"
    if runner is None:
        def runner(argv):
            done = subprocess.run(argv, capture_output=True, text=True, check=False)
            return done.returncode, done.stdout, done.stderr
    try:
        code, stdout, stderr = runner([
            "nvidia-smi",
            "--query-gpu=name,driver_version,memory.free,memory.total",
            "--format=csv,noheader,nounits",
        ])
    except FileNotFoundError:
        return "không có nvidia-smi, không đo được driver hay VRAM"
    if code != 0:
        detail = stderr.strip() or "nvidia-smi lỗi"
        return f"không đo được ({detail})"
    lines = []
    for raw in stdout.splitlines():
        cells = [part.strip() for part in raw.split(",")]
        if len(cells) < 4:
            continue
        name, driver, free_mib, total_mib = cells[0], cells[1], cells[2], cells[3]
        lines.append(f"{name}, driver {driver}, VRAM trống {free_mib} MiB / {total_mib} MiB")
    if not lines:
        return "nvidia-smi không in GPU nào"
    return "; ".join(lines)


def llm_device():
    from study_assistant.llm.gpu_plan import describe_plan, resolve_runtime_plan
    return describe_plan(resolve_runtime_plan())


def file_exists(path: Path):
    def inner():
        if not path.exists():
            raise FileNotFoundError(f"thiếu {path}, chạy scripts/download_models.py")
        return f"{path} ({path.stat().st_size / 1e6:.0f} MB)"
    return inner


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print(f"Máy: {platform.platform()} | {platform.processor()}")
    results = [
        check("Python", python_version),
        check("SQLite FTS5", fts5),
        check("PyMuPDF", module("pymupdf")),
        check("underthesea", module("underthesea")),
        check("faiss-cpu", module("faiss")),
        check("torch", module("torch")),
        check("sentence-transformers", module("sentence_transformers")),
        check("PySide6", module("PySide6")),
        check("llama-cpp-python", llama_backend),
        check("Model LLM", file_exists(config.LLM_PATH)),
        check("Model embedding", file_exists(config.EMBEDDING_DIR / "model.safetensors")),
        check("GPU", gpu_report),
        check("Thiết bị LLM", llm_device),
    ]
    print(f"\n{sum(results)}/{len(results)} mục OK")
    sys.exit(0 if all(results) else 1)
