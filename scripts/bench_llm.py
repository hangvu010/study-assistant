"""Đo Qwen3 local: tok/s, thời gian tới token đầu, RAM, VRAM.

    python scripts/bench_llm.py

Mọi số trong JSON là số đo trên máy ghi ở khóa machine.
Thiếu file GGUF thì các metric để null, không điền số ước lượng.
Kết quả: eval/results/bench_<tên máy>.json
"""
import json
import platform
import subprocess
import sys
import time
from pathlib import Path

import psutil

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from study_assistant import config
from study_assistant.llm.prompts import chatml, user_message

PROMPT = chatml(
    "Bạn là trợ lý học tập. Trả lời một câu tiếng Việt.",
    user_message("(không có nguồn)", "Giải thích một câu: ngăn xếp là gì?"),
)


def empty_metrics() -> dict:
    return {
        "ttft_s": None,
        "decode_tok_s": None,
        "output_tokens": None,
        "prompt_tokens": None,
        "total_s": None,
        "rss_before_mb": None,
        "rss_loaded_mb": None,
        "rss_after_close_mb": None,
        "peak_rss_mb": None,
        "vram_free_mib_before": None,
        "vram_free_mib_after": None,
        "gpu_driver": None,
        "gpu_name": None,
    }


def machine_info() -> dict:
    return {
        "hostname": platform.node(),
        "platform": platform.platform(),
        "processor": platform.processor() or platform.machine(),
        "python": platform.python_version(),
    }


def query_gpu() -> dict:
    """Đọc nvidia-smi. Không có lệnh thì mọi trường null."""
    try:
        done = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,driver_version,memory.free",
             "--format=csv,noheader,nounits"],
            capture_output=True, text=True, check=False,
        )
    except FileNotFoundError:
        return {"name": None, "driver": None, "free_vram_mib": None}
    if done.returncode != 0 or not done.stdout.strip():
        return {"name": None, "driver": None, "free_vram_mib": None}
    cells = [part.strip() for part in done.stdout.splitlines()[0].split(",")]
    if len(cells) < 3:
        return {"name": None, "driver": None, "free_vram_mib": None}
    try:
        free = int(float(cells[2]))
    except ValueError:
        free = None
    return {"name": cells[0], "driver": cells[1], "free_vram_mib": free}


def _peak_rss_mb() -> float:
    # ru_maxrss là đỉnh RSS của tiến trình. Linux trả về KB, Windows trả về byte.
    import sys
    if sys.platform == "win32":
        return psutil.Process().memory_info().peak_wset / 1e6
    import resource
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e3


def metrics_from_stats(stats: dict, rss_before: float, rss_loaded: float, rss_after: float,
                       gpu_before: dict, gpu_after: dict) -> dict:
    """Đổi số engine.generate() đã đo thành tok/s. Không tự nghĩ thêm."""
    metrics = empty_metrics()
    first_ms = stats.get("first_token_ms")
    total_ms = stats.get("total_ms")
    answer_tokens = stats.get("answer_tokens")
    metrics["output_tokens"] = answer_tokens
    metrics["prompt_tokens"] = stats.get("prompt_tokens")
    metrics["rss_before_mb"] = round(rss_before, 1)
    metrics["rss_loaded_mb"] = round(rss_loaded, 1)
    metrics["rss_after_close_mb"] = round(rss_after, 1)
    metrics["peak_rss_mb"] = round(_peak_rss_mb(), 1)
    metrics["gpu_name"] = gpu_before.get("name")
    metrics["gpu_driver"] = gpu_before.get("driver")
    metrics["vram_free_mib_before"] = gpu_before.get("free_vram_mib")
    metrics["vram_free_mib_after"] = gpu_after.get("free_vram_mib")
    if first_ms is not None:
        metrics["ttft_s"] = round(first_ms / 1000, 4)
    if total_ms is not None:
        metrics["total_s"] = round(total_ms / 1000, 4)
    # Token đầu nằm trong ttft. Tốc độ giải mã chỉ tính các token sau đó.
    if (answer_tokens and answer_tokens >= 2 and first_ms is not None and total_ms is not None
            and total_ms > first_ms):
        metrics["decode_tok_s"] = round((answer_tokens - 1) / ((total_ms - first_ms) / 1000), 3)
    return metrics


def missing_model_report(model_path: Path) -> dict:
    return {
        "status": "model_missing",
        "machine": machine_info(),
        "model_path": str(model_path),
        "metrics": empty_metrics(),
        "notes": [
            "Không thấy file GGUF. Không chạy model nên không có tok/s, RAM hay VRAM của lượt sinh.",
        ],
    }


def write_report(report: dict) -> Path:
    out = config.PROJECT_ROOT / "eval" / "results" / f"bench_{platform.node() or 'may'}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


def main() -> int:
    model_path = config.LLM_PATH
    if not model_path.exists():
        path = write_report(missing_model_report(model_path))
        print(f"Chưa có model. Đã ghi {path}")
        return 0

    from study_assistant.llm.engine import LlamaEngine

    rss_before = psutil.Process().memory_info().rss / 1e6
    gpu_before = query_gpu()
    engine = LlamaEngine(model_path)
    try:
        _text, stats = engine.generate(PROMPT)
        # Đo lúc model còn nằm trong tiến trình. Sau close() RSS tụt xuống, không còn là RAM của Qwen.
        rss_loaded = psutil.Process().memory_info().rss / 1e6
    finally:
        engine.close()
        time.sleep(0.2)
    rss_after = psutil.Process().memory_info().rss / 1e6
    gpu_after = query_gpu()
    report = {
        "status": "measured",
        "machine": machine_info(),
        "model_path": str(model_path),
        "metrics": metrics_from_stats(
            stats, rss_before, rss_loaded, rss_after, gpu_before, gpu_after,
        ),
        "raw_stats": stats,
        "notes": [
            "ttft_s là first_token_ms của llama-cpp chia 1000.",
            "decode_tok_s = (answer_tokens - 1) / (total_ms - first_token_ms), đơn vị token/giây.",
            "rss_loaded_mb đo khi model còn mở. rss_after_close_mb đo sau engine.close().",
            "peak_rss_mb là ru_maxrss của cả tiến trình, gồm cả phần test đã chạy trước đó nếu có.",
            "Không có nvidia-smi thì VRAM để null.",
        ],
    }
    path = write_report(report)
    print(json.dumps(
        {k: report[k] for k in ("status", "machine", "metrics")},
        ensure_ascii=False, indent=2,
    ))
    print(f"Đã ghi {path}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
