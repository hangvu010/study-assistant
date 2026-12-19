"""Nhật ký sự cố: để lại dấu vết khi app thoát bất thường, nhất là trên Windows.

Ghi vào `<thư mục dữ liệu>/logs/crash.log` (mặc định `data/logs/crash.log`) ba thứ:
1. faulthandler: crash cấp C (segfault, abort từ llama.cpp, Vulkan, Qt) in ra stack Python của mọi luồng.
2. Lỗi Python không ai bắt (luồng chính và luồng nền) kèm traceback.
3. Cảnh báo, lỗi nghiêm trọng của chính Qt (ví dụ "QThread: Destroyed while thread is still
   running"), mỗi thông báo lặp lại chỉ ghi một lần.

VÌ SAO cần: bản Windows đóng gói exe không có cửa sổ lệnh. Nếu app biến mất mà không có file này
thì không còn gì để điều tra. Gửi file `crash.log` cho người sửa lỗi là đủ.
"""
import datetime
import faulthandler
import platform
import sys
import threading
import traceback
from pathlib import Path

MAX_BYTES = 1_000_000

_state: dict = {}


def _now() -> str:
    return datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z")


def _write(text: str) -> None:
    handle = _state.get("file")
    if handle is None or handle.closed:
        return
    handle.write(text if text.endswith("\n") else text + "\n")
    handle.flush()


def log_path(logs_dir: Path) -> Path:
    return Path(logs_dir) / "crash.log"


def install(logs_dir: Path) -> Path:
    """Bật nhật ký. Gọi một lần, sớm nhất có thể (trước QApplication). Trả về đường dẫn file."""
    if _state:
        uninstall()
    folder = Path(logs_dir)
    folder.mkdir(parents=True, exist_ok=True)
    path = log_path(folder)
    if path.exists() and path.stat().st_size > MAX_BYTES:
        path.replace(path.with_suffix(".log.1"))   # giữ một bản cũ, không để file phình mãi
    handle = open(path, "a", encoding="utf-8", buffering=1)  # noqa: SIM115 - mở suốt đời tiến trình
    _state.update(file=handle, seen=set(), old_excepthook=sys.excepthook,
                  old_thread_hook=threading.excepthook)
    _write(f"\n===== Bắt đầu {_now()} | Python {platform.python_version()} | "
           f"{platform.platform()} =====")
    faulthandler.enable(file=handle, all_threads=True)

    def excepthook(exc_type, exc, tb):
        _write(f"[{_now()}] Lỗi Python không bắt:\n" + "".join(traceback.format_exception(
            exc_type, exc, tb)))
        _state["old_excepthook"](exc_type, exc, tb)

    def thread_hook(args):
        name = args.thread.name if args.thread else "?"
        _write(f"[{_now()}] Lỗi trong luồng {name}:\n" + "".join(traceback.format_exception(
            args.exc_type, args.exc_value, args.exc_traceback)))
        _state["old_thread_hook"](args)

    sys.excepthook = excepthook
    threading.excepthook = thread_hook
    _install_qt_handler()
    return path


def _install_qt_handler() -> None:
    try:
        from PySide6.QtCore import QtMsgType, qInstallMessageHandler
    except ImportError:  # chạy tool không có Qt
        return
    levels = {QtMsgType.QtWarningMsg: "CẢNH BÁO", QtMsgType.QtCriticalMsg: "NGHIÊM TRỌNG",
              QtMsgType.QtFatalMsg: "CHẾT"}

    def handler(kind, _context, message):
        label = levels.get(kind)
        if label is None:
            return
        if message not in _state["seen"] and len(_state["seen"]) < 500:
            _state["seen"].add(message)
            _write(f"[{_now()}] Qt {label}: {message}")
        if sys.stderr is not None:
            sys.stderr.write(message + "\n")   # vẫn hiện ở cửa sổ lệnh như trước

    qInstallMessageHandler(handler)
    _state["qt_handler"] = handler   # giữ tham chiếu để Python không dọn mất


def note(text: str) -> None:
    """Ghi một dòng có giờ, ví dụ mốc "đã khởi động model" để biết app chết sau mốc nào."""
    _write(f"[{_now()}] {text}")


def uninstall() -> None:
    if not _state:
        return
    faulthandler.disable()
    sys.excepthook = _state["old_excepthook"]
    threading.excepthook = _state["old_thread_hook"]
    try:
        from PySide6.QtCore import qInstallMessageHandler
        qInstallMessageHandler(None)
    except ImportError:
        pass
    _write(f"===== Kết thúc bình thường {_now()} =====")
    _state["file"].close()
    _state.clear()
