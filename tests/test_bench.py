import json
import time

from scripts.bench_llm import main, measure, missing_model_report


def test_thieu_model_khong_dien_so(tmp_path):
    out = tmp_path / "bench.json"
    code = main(["--model", str(tmp_path / "khong-co.gguf"), "--out", str(out)])
    assert code == 0
    report = json.loads(out.read_text(encoding="utf-8"))
    assert report["status"] == "model_missing"
    assert report["metrics"]["decode_tok_s"] is None
    assert report["metrics"]["ttft_s"] is None
    assert report["metrics"]["output_tokens"] is None
    assert report["machine"]["platform"]
    assert report["machine"]["hostname"]


def test_do_that_tren_generator_gia():
    def generate():
        time.sleep(0.01)
        yield "một"
        time.sleep(0.02)
        yield "hai"

    report = measure(
        generate,
        gpu_probe=lambda: {"driver": None, "free_vram_mib": None},
        rss_probe=lambda: 12.5,
    )
    assert report["status"] == "measured"
    assert report["metrics"]["output_tokens"] == 2
    assert report["metrics"]["ttft_s"] >= 0.01
    assert report["metrics"]["decode_tok_s"] > 0
    assert report["metrics"]["rss_before_mb"] == 12.5
    assert report["metrics"]["vram_free_mib_before"] is None
    assert report["machine"]["python"]


def test_mot_token_khong_co_toc_do_giai_ma():
    report = measure(lambda: iter(["chỉ một"]), rss_probe=lambda: 1.0)
    assert report["metrics"]["output_tokens"] == 1
    assert report["metrics"]["decode_tok_s"] is None
    assert report["metrics"]["ttft_s"] is not None


def test_bao_cao_thieu_model_co_may():
    report = missing_model_report("models/khong.gguf")
    assert report["metrics"]["rss_before_mb"] is None
    assert "không chạy model" in report["notes"][0]
