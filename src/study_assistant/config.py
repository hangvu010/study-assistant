"""Mọi đường dẫn và hằng số cấu hình nằm ở một chỗ.

VÌ SAO gom về một file: khi bảo vệ, thầy hỏi "chunk dài bao nhiêu, lấy mấy đoạn?"
thì chỉ cần mở file này. Đổi số ở đây, cả app đổi theo.
"""
import os
import sys
from pathlib import Path


def app_root() -> Path:
    """Thư mục gốc của app: cạnh file .exe khi đóng gói PyInstaller, hoặc gốc repo khi dev."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


# Thư mục gốc của dự án (chứa README.md ở chế độ dev, hoặc chứa StudyAssistant.exe khi đóng gói).
PROJECT_ROOT = app_root()

# Cho phép đổi chỗ để model/dữ liệu bằng biến môi trường (ví dụ ổ D: còn trống nhiều hơn).
MODELS_DIR = Path(os.environ.get("SA_MODELS_DIR", PROJECT_ROOT / "models"))
DATA_DIR = Path(os.environ.get("SA_DATA_DIR", PROJECT_ROOT / "data"))

LLM_PATH = Path(os.environ.get("SA_LLM_PATH", MODELS_DIR / "llm" / "Qwen3-1.7B-Q4_K_M.gguf"))
EMBEDDING_DIR = MODELS_DIR / "embedding" / "multilingual-e5-small"

# --- Chia đoạn (chunk) ---
CHUNK_TOKENS = 300      # mục tiêu mỗi đoạn; gọn để mỗi đoạn tập trung một ý và dễ khớp trang
CHUNK_OVERLAP = 50      # lặp lại ~50 token cuối đoạn trước để không cắt đôi một ý

# --- Tìm kiếm ---
TOP_K_EACH = 15         # lấy 15 kết quả từ BM25 và 15 từ FAISS
TOP_K_FINAL = 5         # sau khi hợp nhất bằng RRF chỉ giữ 5 đoạn đưa cho LLM
RRF_K = 60              # hằng số trong công thức RRF (giá trị chuẩn trong bài báo gốc)
CONTEXT_BUDGET = 2400   # tối đa 2400 token Qwen cho phần ngữ cảnh
# Ngưỡng bằng chứng: nếu đoạn giống nhất có độ tương đồng cosine thấp hơn số này
# thì coi như tài liệu không nói gì về câu hỏi -> từ chối, không gọi LLM.
# Số này được chọn bằng cách đo trên tài liệu mẫu (xem CHANGELOG), không phải đoán.
MIN_DENSE_SCORE = float(os.environ.get("SA_MIN_DENSE_SCORE", "0.75"))
# Nếu BM25 khớp từ khóa tốt thì nới ngưỡng vector để không từ chối oan (ví dụ hỏi Việt–Anh).
MIN_DENSE_WITH_BM25 = float(os.environ.get("SA_MIN_DENSE_WITH_BM25", "0.68"))
MIN_BM25_SCORE = float(os.environ.get("SA_MIN_BM25_SCORE", "1.5"))

# --- LLM ---
N_CTX = 4096
# -1 = đưa hết layer lên GPU (bản CUDA/Vulkan). Bản CPU sẽ tự bỏ qua giá trị này.
N_GPU_LAYERS = int(os.environ.get("SA_N_GPU_LAYERS", "-1"))
TEMPERATURE = 0.2
TOP_P = 0.8
TOP_K = 20
PRESENCE_PENALTY = 0.4
MAX_ANSWER_TOKENS = 768

REFUSAL_TEXT = "Không tìm thấy thông tin này trong tài liệu của notebook."


def db_path() -> Path:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    return DATA_DIR / "app.db"


def logs_dir() -> Path:
    d = DATA_DIR / "logs"
    d.mkdir(parents=True, exist_ok=True)
    return d


def faiss_dir() -> Path:
    d = DATA_DIR / "faiss"
    d.mkdir(parents=True, exist_ok=True)
    return d
