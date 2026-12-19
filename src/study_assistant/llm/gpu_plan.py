"""Chọn GPU Vulkan trước khi llama.cpp khởi tạo.

Trên máy Vũ Hà, ggml-vulkan in hai thiết bị: 0 là Intel UHD (uma: 1), 1 là
GTX 1650 Max-Q (uma: 0). `main_gpu` của llama-cpp-python bị bỏ qua khi
split_mode là LAYER (mặc định), nên không dùng nó để chọn card.

Cơ chế đúng của ggml-vulkan, theo tác giả backend (0cc4m): biến
`GGML_VK_VISIBLE_DEVICES` lọc thiết bị theo chỉ số, giống CUDA_VISIBLE_DEVICES.
Biến này được đọc lúc `llama_backend_init()`, nên phải gán trước lần tạo Llama đầu tiên.
https://github.com/ggml-org/llama.cpp/issues/5259
https://github.com/ggml-org/llama.cpp/discussions/12443
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass

_DEVICE_RE = re.compile(
    r"ggml_vulkan:\s*(\d+)\s*=\s*(.*?)\s*\|\s*uma:\s*([01])",
)


@dataclass(frozen=True)
class VulkanDevice:
    index: int
    name: str
    uma: bool


@dataclass(frozen=True)
class GpuPlan:
    """backend 'cpu' thì n_gpu_layers = 0. 'vulkan' thì đẩy layer và lọc thiết bị."""

    backend: str
    n_gpu_layers: int
    visible_devices: str | None
    label: str
    reason: str


def parse_ggml_vulkan_log(text: str) -> list[VulkanDevice]:
    """Đọc các dòng `ggml_vulkan: i = tên | uma: 0|1` do llama.cpp in ra stderr."""
    devices: list[VulkanDevice] = []
    for match in _DEVICE_RE.finditer(text):
        devices.append(
            VulkanDevice(int(match.group(1)), match.group(2).strip(), match.group(3) == "1")
        )
    return devices


def plan_gpu(
    devices: list[VulkanDevice],
    *,
    sa_vk_device: str | None = None,
    visible_env: str | None = None,
    gpu_offload: bool = True,
) -> GpuPlan:
    """Chọn một card. Không ghi biến môi trường — việc đó là `apply_plan`."""
    override = (sa_vk_device or "").strip()
    if override.lower() == "cpu":
        return GpuPlan("cpu", 0, None, "CPU", "SA_VK_DEVICE=cpu")

    if visible_env:
        # Người dùng đã lọc thiết bị. Không đè, vì ggml đã đọc chỉ số theo cách của họ.
        layers = -1 if gpu_offload else 0
        backend = "vulkan" if gpu_offload else "cpu"
        return GpuPlan(
            backend, layers, None,
            f"GGML_VK_VISIBLE_DEVICES={visible_env}",
            "giữ GGML_VK_VISIBLE_DEVICES sẵn có",
        )

    if override.isdigit():
        index = int(override)
        found = next((item for item in devices if item.index == index), None)
        if found is None or not gpu_offload:
            return GpuPlan(
                "cpu", 0, None, "CPU",
                f"SA_VK_DEVICE={index} không dùng được, chạy CPU",
            )
        return GpuPlan("vulkan", -1, str(index), found.name, f"SA_VK_DEVICE={index}")

    if not gpu_offload or not devices:
        return GpuPlan(
            "cpu", 0, None, "CPU",
            "bản llama-cpp không offload GPU hoặc không thấy thiết bị Vulkan",
        )

    discrete = [item for item in devices if not item.uma]
    if discrete:
        chosen = discrete[0]
        return GpuPlan(
            "vulkan", -1, str(chosen.index), chosen.name,
            "chọn GPU rời (uma: 0), không dùng iGPU",
        )
    chosen = devices[0]
    return GpuPlan(
        "vulkan", -1, str(chosen.index), chosen.name,
        "không có GPU rời, dùng thiết bị Vulkan đầu tiên",
    )


def probe_vulkan_log() -> str:
    """In danh sách thiết bị bằng một tiến trình con, trước khi tiến trình này khởi tạo backend.

    Tiến trình con gọi llama_backend_init() rồi thoát. Log ggml-vulkan nằm ở stderr.
    Bản CPU không in dòng nào.
    """
    import subprocess
    import sys

    code = "import llama_cpp.llama_cpp as lc\nlc.llama_backend_init()\n"
    cmd = (
        [sys.executable, "--probe-vulkan"]
        if getattr(sys, "frozen", False)
        else [sys.executable, "-c", code]
    )
    kwargs = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)} if os.name == "nt" else {}
    try:
        done = subprocess.run(
            cmd,
            capture_output=True, text=True, timeout=30, check=False, **kwargs,
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return f"{done.stderr or ''}\n{done.stdout or ''}"


def gpu_offload_supported() -> bool:
    try:
        import llama_cpp.llama_cpp as lc
    except (ImportError, OSError):
        return False
    try:
        return bool(lc.llama_supports_gpu_offload())
    except (AttributeError, OSError):
        return False


_CACHED: GpuPlan | None = None


def resolve_runtime_plan() -> GpuPlan:
    """Một kế hoạch cho cả tiến trình. check_env và LlamaEngine dùng chung."""
    global _CACHED
    if _CACHED is None:
        override = (os.environ.get("SA_VK_DEVICE") or "").strip()
        if override.lower() == "cpu":
            # Người dùng đã ép chạy CPU -> không tốn tiến trình con dò Vulkan.
            _CACHED = GpuPlan("cpu", 0, None, "CPU", "SA_VK_DEVICE=cpu")
        else:
            _CACHED = plan_gpu(
                parse_ggml_vulkan_log(probe_vulkan_log()),
                sa_vk_device=override or None,
                visible_env=os.environ.get("GGML_VK_VISIBLE_DEVICES"),
                gpu_offload=gpu_offload_supported(),
            )
    return _CACHED


def describe_plan(plan: GpuPlan) -> str:
    if plan.backend == "cpu":
        return f"CPU ({plan.reason})"
    return f"Vulkan: {plan.label} ({plan.reason})"


def apply_plan(plan: GpuPlan, env: dict[str, str] | None = None) -> None:
    """Gán GGML_VK_VISIBLE_DEVICES nếu chưa có. Gọi trước llama_backend_init()."""
    target = os.environ if env is None else env
    if plan.visible_devices is None or "GGML_VK_VISIBLE_DEVICES" in target:
        return
    target["GGML_VK_VISIBLE_DEVICES"] = plan.visible_devices


def open_with_cpu_fallback(factory, n_gpu_layers: int):
    """factory(n_gpu_layers) tạo Llama. Lỗi lúc đẩy GPU thì thử lại với 0 layer.

    Bản Vulkan thiếu device hoặc hết VRAM vẫn nạp được thư viện. n_gpu_layers=0
    giữ tiến trình sống trên CPU thay vì làm sập cửa sổ.
    """
    try:
        return factory(n_gpu_layers), False
    except Exception:
        if n_gpu_layers == 0:
            raise
        return factory(0), True
