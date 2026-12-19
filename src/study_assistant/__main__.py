"""Điểm vào: `python -m study_assistant` mở giao diện.

Hỗ trợ hai cờ nội bộ phục vụ bản đóng gói PyInstaller (console=False):
  --probe-vulkan             khởi tạo llama_backend_init() trong tiến trình con rồi thoát.
  --smoke-test [--smoke-out] tự kiểm tra toàn bộ module/model/UI và ghi JSON kết quả.
"""
import json
import sys
import tempfile
import traceback
from pathlib import Path


def _run_probe_vulkan() -> int:
    import llama_cpp.llama_cpp as lc

    lc.llama_backend_init()
    return 0


def _run_smoke_test(argv: list[str]) -> int:
    out_path: Path | None = None
    if "--smoke-out" in argv:
        idx = argv.index("--smoke-out")
        if idx + 1 < len(argv):
            out_path = Path(argv[idx + 1])

    result: dict = {"ok": False, "frozen": bool(getattr(sys, "frozen", False))}
    try:
        import docx  # noqa: F401
        import faiss  # noqa: F401
        import pptx  # noqa: F401
        import pymupdf  # noqa: F401
        from PySide6.QtWidgets import QApplication

        from study_assistant import config
        from study_assistant.core.model_manager import ModelManager
        from study_assistant.llm import gpu_plan
        from study_assistant.nlp.vi_tokenize import segment
        from study_assistant.storage import db
        from study_assistant.ui import icons
        from study_assistant.ui.main_window import MainWindow

        result["app_root"] = str(config.app_root())
        result["llm_path"] = str(config.LLM_PATH)
        result["llm_exists"] = config.LLM_PATH.is_file()
        result["schema_exists"] = db.SCHEMA_FILE.is_file()
        result["icons_count"] = len(icons.available())
        result["segmented"] = segment("Thuật toán sắp xếp")

        with tempfile.TemporaryDirectory(prefix="sa_smoke_db_") as tmp:
            conn = db.connect(Path(tmp) / "smoke.db")
            nb = db.create_notebook(conn, "Smoke")
            result["db_ok"] = nb > 0
            conn.close()

        plan = gpu_plan.resolve_runtime_plan()
        result["gpu_plan"] = {
            "backend": plan.backend,
            "label": plan.label,
            "reason": plan.reason,
            "visible_devices": plan.visible_devices,
        }

        models = ModelManager()
        try:
            vec = models.get_embedder().encode_query("kiểm thử")
            result["embedding_dim"] = int(vec.shape[0])
        finally:
            models.release_all()

        app = QApplication.instance() or QApplication([])
        window = MainWindow()
        window.close()
        app.processEvents()
        result["main_window_ok"] = True

        result["ok"] = bool(
            result["llm_exists"]
            and result["schema_exists"]
            and result["icons_count"] > 0
            and result["db_ok"]
            and result["embedding_dim"] == 384
            and result["main_window_ok"]
        )
        code = 0 if result["ok"] else 1
    except Exception as exc:  # noqa: BLE001 - ghi mọi lỗi vào JSON vì bản exe console=False
        result["error"] = f"{type(exc).__name__}: {exc}"
        result["traceback"] = traceback.format_exc()
        code = 1

    payload = json.dumps(result, ensure_ascii=False, indent=2)
    if out_path is not None:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(payload, encoding="utf-8")
    elif sys.stdout is not None:
        print(payload)
    return code


if __name__ == "__main__":
    if "--probe-vulkan" in sys.argv[1:]:
        raise SystemExit(_run_probe_vulkan())
    if "--smoke-test" in sys.argv[1:]:
        raise SystemExit(_run_smoke_test(sys.argv[1:]))

    from study_assistant.app import main

    raise SystemExit(main())
