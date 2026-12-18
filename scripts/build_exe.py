"""Đóng gói Study Assistant thành thư mục chạy độc lập (PyInstaller onedir), model để ngoài exe.

Chạy từ thư mục gốc repo (sau khi kích hoạt .venv):
    python scripts/build_exe.py
"""
import importlib.util
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Console Windows mặc định cp1252 không in được tiếng Việt; luôn in UTF-8.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")


def main() -> int:
    if importlib.util.find_spec("PyInstaller") is None:
        print("Chưa cài PyInstaller. Hãy chạy lệnh sau rồi thử lại:")
        print("    pip install pyinstaller")
        return 1

    spec = ROOT / "packaging" / "study_assistant.spec"
    if not spec.is_file():
        print(f"Không thấy file spec: {spec}")
        return 1

    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", str(spec)]
    print("Đang đóng gói:", " ".join(cmd))
    res = subprocess.run(cmd, cwd=ROOT, check=False)
    if res.returncode != 0:
        return res.returncode

    exe = ROOT / "dist" / "StudyAssistant" / "StudyAssistant.exe"
    if not exe.is_file():
        print(f"Đóng gói xong nhưng chưa thấy file thực thi: {exe}")
        return 1

    print("\nĐóng gói thành công:", exe)
    print("Bước tiếp theo trước khi chạy trên máy mới:")
    print(f"  1. Chép thư mục models\\ đặt cạnh StudyAssistant.exe (tức {exe.parent / 'models'}).")
    print("  2. Hoặc đặt biến môi trường SA_MODELS_DIR trỏ tới nơi chứa model.")
    print("  3. Mở StudyAssistant.exe để kiểm tra khởi động, nạp tài liệu và hỏi đáp.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
