import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _load(filename: str, name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_gpu_report_when_nvidia_smi_missing():
    check_env = _load("check_env.py", "check_env_gpu")

    def runner(_argv):
        raise FileNotFoundError("nvidia-smi")

    text = check_env.gpu_report(runner)
    assert "không đo được" in text
    assert "1650" not in text


def test_gpu_report_parses_driver_and_free_vram():
    check_env = _load("check_env.py", "check_env_gpu_ok")

    def runner(_argv):
        return 0, "NVIDIA GeForce GTX 1650, 456.71, 2048, 4096\n", ""

    text = check_env.gpu_report(runner)
    assert "driver 456.71" in text
    assert "2048 MiB" in text


def test_bench_does_not_invent_tok_s_from_one_token():
    bench = _load("bench_llm.py", "bench_llm_mod")
    metrics = bench.metrics_from_stats(
        {"first_token_ms": 100, "total_ms": 100, "answer_tokens": 1, "prompt_tokens": 10},
        100.0, 200.0, 110.0,
        {"name": None, "driver": None, "free_vram_mib": None},
        {"name": None, "driver": None, "free_vram_mib": None},
    )
    assert metrics["decode_tok_s"] is None
    assert metrics["ttft_s"] == 0.1
    assert metrics["output_tokens"] == 1
    assert metrics["vram_free_mib_before"] is None


def test_missing_model_report_has_null_metrics(tmp_path):
    bench = _load("bench_llm.py", "bench_llm_missing")
    report = bench.missing_model_report(tmp_path / "khong.gguf")
    assert report["status"] == "model_missing"
    assert report["metrics"]["decode_tok_s"] is None
    assert report["metrics"]["ttft_s"] is None
    assert report["machine"]["platform"]
