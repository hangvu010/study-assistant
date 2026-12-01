"""Tải 2 model cần cho MVP vào thư mục models/ (chạy MỘT lần, cần internet).

    python scripts/download_models.py

Sau bước này app chạy hoàn toàn offline.
- LLM: unsloth/Qwen3-1.7B-GGUF, file Qwen3-1.7B-Q4_K_M.gguf (~1,1 GB, Apache-2.0)
  (repo chính thức Qwen/Qwen3-1.7B-GGUF chỉ có bản Q8_0, nên dùng bản lượng tử hoá của Unsloth)
- Embedding: intfloat/multilingual-e5-small (~470 MB, MIT), chỉ tải file cần cho PyTorch.
"""
import sys
from pathlib import Path

from huggingface_hub import hf_hub_download, snapshot_download

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from study_assistant import config

E5_FILES = ["config.json", "model.safetensors", "modules.json", "sentence_bert_config.json",
            "special_tokens_map.json", "tokenizer.json", "tokenizer_config.json",
            "sentencepiece.bpe.model", "1_Pooling/*"]


def main() -> None:
    (config.MODELS_DIR / "llm").mkdir(parents=True, exist_ok=True)
    print("Tải Qwen3-1.7B Q4_K_M ...")
    hf_hub_download("unsloth/Qwen3-1.7B-GGUF", "Qwen3-1.7B-Q4_K_M.gguf",
                    local_dir=config.MODELS_DIR / "llm")
    print("Tải multilingual-e5-small ...")
    snapshot_download("intfloat/multilingual-e5-small", allow_patterns=E5_FILES,
                      local_dir=config.EMBEDDING_DIR)
    print("Xong. Model nằm ở:", config.MODELS_DIR)


if __name__ == "__main__":
    main()
