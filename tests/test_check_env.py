from check_env import collect_report, format_report, query_gpu


def test_khong_co_nvidia_smi():
    def runner(_argv):
        raise FileNotFoundError("nvidia-smi")

    gpu = query_gpu(runner)
    assert gpu["available"] is False
    assert gpu["driver"] is None
    text = format_report(collect_report(runner))
    assert "không đo được" in text
    assert "GTX 1650" not in text


def test_doc_driver_va_vram():
    def runner(_argv):
        return 0, "NVIDIA GeForce GTX 1650, 456.71, 2048, 4096\n", ""

    gpu = query_gpu(runner)
    assert gpu["available"] is True
    assert gpu["driver"] == "456.71"
    assert gpu["gpus"][0]["free_vram_mib"] == 2048
    text = format_report(collect_report(runner))
    assert "Driver: 456.71" in text
    assert "2048 MiB" in text


def test_nvidia_smi_loi_khong_bịa_so():
    def runner(_argv):
        return 1, "", "driver failed"

    gpu = query_gpu(runner)
    assert gpu["driver"] is None
    assert gpu["gpus"] == []
