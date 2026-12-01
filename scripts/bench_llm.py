"""Đo tok/s, thời gian tới token đầu, RAM và VRAM của Qwen3 local.

Mọi số trong JSON là số đo trên máy ghi ở khóa `machine`.
Thiếu file GGUF thì các metric để null, không điền số ước lượng.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections.abc import Callable, Iterator
from datetime import datetime, timezone
from pathlib import Path

import psutil

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from study_assistant.machine import machine_info  # noqa: E402

MetricProbe = Callable[[], dict]


def empty_metrics() -> dict:
    return {
        "ttft_s": None,
        "decode_tok_s": None,
        "output_tokens": None,
        "rss_before_mb": None,
        "rss_after_mb": None,
        "vram_free_mib_before": None,
        "vram_free_mib_after": None,
        "gpu_driver": None,
    }


def rss_mb() -> float:
    return psutil.Process().memory_info().rss / (1024 * 1024)


def measure(
    generate: Callable[[], Iterator[str]],
    gpu_probe: MetricProbe | None = None,
    rss_probe: Callable[[], float] | None = None,
) -> dict:
    """Đo một lượt sinh token.

    decode_tok_s = (số token sau token đầu) / (thời gian sau token đầu).
    Một token thì không đủ để tính tốc độ giải mã, để null.
    """
    probe_rss = rss_probe or rss_mb
    before_gpu = gpu_probe() if gpu_probe else {}
    rss_before = probe_rss()
    started = time.perf_counter()
    first_at: float | None = None
    count = 0
    for token in generate():
        if token is None or token == "":
            continue
        count += 1
        if first_at is None:
            first_at = time.perf_counter()
    finished = time.perf_counter()
    rss_after = probe_rss()
    after_gpu = gpu_probe() if gpu_probe else {}

    ttft = None if first_at is None else first_at - started
    decode = None
    if first_at is not None and count >= 2:
        elapsed = finished - first_at
        if elapsed > 0:
            decode = (count - 1) / elapsed
    metrics = empty_metrics()
    metrics.update(
        {
            "ttft_s": ttft,
            "decode_tok_s": decode,
            "output_tokens": count,
            "rss_before_mb": rss_before,
            "rss_after_mb": rss_after,
            "vram_free_mib_before": before_gpu.get("free_vram_mib"),
            "vram_free_mib_after": after_gpu.get("free_vram_mib"),
            "gpu_driver": before_gpu.get("driver"),
        }
    )
    return {
        "status": "measured",
        "machine": machine_info(),
        "metrics": metrics,
        "notes": [
            "ttft_s là thời gian từ lúc gọi sinh tới token khác rỗng đầu tiên.",
            "decode_tok_s không tính token đầu, vì token đầu nằm trong ttft.",
        ],
    }


def missing_model_report(model_path: str) -> dict:
    metrics = empty_metrics()
    return {
        "status": "model_missing",
        "machine": machine_info(),
        "model_path": model_path,
        "metrics": metrics,
        "notes": [
            "Không thấy file GGUF. Không đo tok/s hay VRAM của model vì không chạy model."
        ],
    }


def write_report(report: dict, out: Path) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


def _gpu_probe() -> dict:
    from check_env import query_gpu

    gpu = query_gpu()
    if not gpu["available"] or not gpu["gpus"]:
        return {"driver": None, "free_vram_mib": None}
    first = gpu["gpus"][0]
    return {"driver": first["driver"], "free_vram_mib": first["free_vram_mib"]}


def _generate_from_gguf(model_path: str, prompt: str) -> Iterator[str]:
    from study_assistant.llm import QwenLlama

    model = QwenLlama(model_path)
    try:
        # Một lượt không stream vẫn cho biết tổng token nếu bindings không stream.
        # Stream để lấy token đầu. create_chat_completion(stream=True) trả từng mảnh.
        try:
            chunks = model._llm.create_chat_completion(
                messages=[{"role": "user", "content": prompt}],
                temperature=0.2,
                max_tokens=64,
                stream=True,
                chat_template_kwargs={"enable_thinking": False},
            )
        except TypeError:
            chunks = model._llm.create_chat_completion(
                messages=[{"role": "user", "content": prompt}],
                temperature=0.2,
                max_tokens=64,
                stream=True,
            )
        for chunk in chunks:
            delta = chunk["choices"][0].get("delta") or {}
            text = delta.get("content") or ""
            if text:
                yield text
    finally:
        model.close()


def default_out_path() -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return Path("eval") / "results" / f"bench-{stamp}.json"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Đo LLM local, ghi JSON")
    parser.add_argument("--model", default="models/Qwen3-1.7B-Q4_K_M.gguf")
    parser.add_argument("--prompt", default="Giải thích ngắn RSA là gì, dựa trên một câu.")
    parser.add_argument("--out", default=None)
    args = parser.parse_args(argv)
    out = Path(args.out) if args.out else default_out_path()
    model = Path(args.model)
    if not model.is_file():
        report = missing_model_report(str(model))
        write_report(report, out)
        print(f"Chưa có model. Đã ghi {out}")
        return 0

    def generate() -> Iterator[str]:
        yield from _generate_from_gguf(str(model), args.prompt)

    report = measure(generate, gpu_probe=_gpu_probe)
    report["model_path"] = str(model)
    write_report(report, out)
    print(f"Đã ghi {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
