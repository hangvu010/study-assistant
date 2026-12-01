import contextlib

from study_assistant.llm.gpu_plan import (
    VulkanDevice,
    apply_plan,
    open_with_cpu_fallback,
    parse_ggml_vulkan_log,
    plan_gpu,
)
from study_assistant.llm.warmup import warm_llm

LOG = """
ggml_vulkan: Found 2 Vulkan devices:
ggml_vulkan: 0 = Intel(R) UHD Graphics (Intel) | uma: 1 | fp16: 1 | warp size: 32
ggml_vulkan: 1 = NVIDIA GeForce GTX 1650 Max-Q (NVIDIA) | uma: 0 | fp16: 1 | warp size: 32
"""


def test_parse_student_machine_log():
    devices = parse_ggml_vulkan_log(LOG)
    assert [(d.index, d.uma) for d in devices] == [(0, True), (1, False)]
    assert "1650" in devices[1].name


def test_prefers_discrete_over_intel_uma():
    devices = parse_ggml_vulkan_log(LOG)
    plan = plan_gpu(devices, gpu_offload=True)
    assert plan.backend == "vulkan"
    assert plan.visible_devices == "1"
    assert plan.n_gpu_layers == -1
    assert "1650" in plan.label


def test_only_igpu_still_uses_vulkan():
    devices = [VulkanDevice(0, "Intel UHD", True)]
    plan = plan_gpu(devices, gpu_offload=True)
    assert plan.backend == "vulkan"
    assert plan.visible_devices == "0"


def test_no_device_or_cpu_build_falls_back():
    plan = plan_gpu([], gpu_offload=False)
    assert plan.backend == "cpu"
    assert plan.n_gpu_layers == 0
    assert plan.visible_devices is None


def test_sa_vk_device_cpu_forces_cpu():
    devices = parse_ggml_vulkan_log(LOG)
    plan = plan_gpu(devices, sa_vk_device="cpu", gpu_offload=True)
    assert plan.backend == "cpu"
    assert plan.n_gpu_layers == 0


def test_sa_vk_device_index_overrides_heuristic():
    devices = parse_ggml_vulkan_log(LOG)
    plan = plan_gpu(devices, sa_vk_device="0", gpu_offload=True)
    assert plan.visible_devices == "0"
    assert "UHD" in plan.label


def test_unknown_index_falls_back_to_cpu():
    devices = parse_ggml_vulkan_log(LOG)
    plan = plan_gpu(devices, sa_vk_device="9", gpu_offload=True)
    assert plan.backend == "cpu"


def test_existing_visible_devices_is_not_replaced():
    devices = parse_ggml_vulkan_log(LOG)
    plan = plan_gpu(devices, visible_env="0", gpu_offload=True)
    env = {"GGML_VK_VISIBLE_DEVICES": "0"}
    apply_plan(plan, env)
    assert env["GGML_VK_VISIBLE_DEVICES"] == "0"
    assert plan.visible_devices is None


def test_apply_plan_sets_visible_devices_before_init():
    devices = parse_ggml_vulkan_log(LOG)
    plan = plan_gpu(devices, gpu_offload=True)
    env = {}
    apply_plan(plan, env)
    assert env["GGML_VK_VISIBLE_DEVICES"] == "1"


def test_vulkan_load_error_retries_on_cpu():
    calls = []

    def factory(layers):
        calls.append(layers)
        if layers != 0:
            raise RuntimeError("vulkan device lost")
        return "cpu-llama"

    model, fell_back = open_with_cpu_fallback(factory, -1)
    assert model == "cpu-llama"
    assert fell_back is True
    assert calls == [-1, 0]


def test_cpu_load_error_is_not_swallowed():
    def factory(layers):
        raise RuntimeError("missing gguf")

    try:
        open_with_cpu_fallback(factory, 0)
    except RuntimeError as exc:
        assert "gguf" in str(exc)
    else:
        raise AssertionError("phải ném lỗi khi CPU cũng thất bại")


class _Engine:
    def __init__(self):
        self.max_tokens = None
        self.plan = type("P", (), {"label": "GTX 1650"})()
        self.fell_back_to_cpu = False

    def generate(self, prompt, on_token=None, cancel=None, max_tokens=768):
        self.max_tokens = max_tokens
        return "x", {}


class _Models:
    def __init__(self, engine):
        self.engine = engine

    def hold(self):
        return contextlib.nullcontext()

    def get_llm(self):
        return self.engine


def test_warmup_generates_one_token_through_manager(tmp_path):
    model = tmp_path / "tiny.gguf"
    model.write_bytes(b"x")
    engine = _Engine()
    message = warm_llm(_Models(engine), model)
    assert engine.max_tokens == 1
    assert "sẵn sàng" in message
    assert "1650" in message


def test_warmup_skips_when_gguf_missing(tmp_path):
    message = warm_llm(_Models(_Engine()), tmp_path / "khong.gguf")
    assert "bỏ qua" in message
