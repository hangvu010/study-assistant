"""Tải model cần cho app vào thư mục models/ (chạy MỘT lần, cần internet).

    python scripts/download_models.py          # mặc định: Qwen3-4B-Q4_K_M (~2,5 GB) + e5-small (~470 MB)
    python scripts/download_models.py --lite   # bản nhẹ cho máy thuần CPU: Qwen3-1.7B-Q4_K_M (~1,1 GB)

Sau bước này app chạy hoàn toàn offline.
- LLM mặc định: unsloth/Qwen3-4B-GGUF, file Qwen3-4B-Q4_K_M.gguf (~2,5 GB, Apache-2.0)
- LLM nhẹ (tùy chọn --lite): unsloth/Qwen3-1.7B-GGUF, file Qwen3-1.7B-Q4_K_M.gguf (~1,1 GB, Apache-2.0)
- Embedding: intfloat/multilingual-e5-small (~470 MB, MIT), chỉ tải file cần cho PyTorch.
"""
import argparse
import sys
from pathlib import Path

from huggingface_hub import hf_hub_download, snapshot_download

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from study_assistant import config

E5_FILES = ["config.json", "model.safetensors", "modules.json", "sentence_bert_config.json",
            "special_tokens_map.json", "tokenizer.json", "tokenizer_config.json",
            "sentencepiece.bpe.model", "1_Pooling/*"]


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Tải model LLM và embedding cho Study Assistant.")
    parser.add_argument(
        "--lite",
        action="store_true",
        help="Tải Qwen3-1.7B-Q4_K_M.gguf (~1,1 GB) thay cho Qwen3-4B mặc định.",
    )
    args = parser.parse_args(argv)

    (config.MODELS_DIR / "llm").mkdir(parents=True, exist_ok=True)
    if args.lite:
        repo, filename = "unsloth/Qwen3-1.7B-GGUF", "Qwen3-1.7B-Q4_K_M.gguf"
    else:
        repo, filename = "unsloth/Qwen3-4B-GGUF", "Qwen3-4B-Q4_K_M.gguf"
    print(f"Tải {filename} ...")
    hf_hub_download(repo, filename, local_dir=config.MODELS_DIR / "llm")
    print("Tải multilingual-e5-small ...")
    snapshot_download("intfloat/multilingual-e5-small", allow_patterns=E5_FILES,
                      local_dir=config.EMBEDDING_DIR)
    print("Xong. Model nằm ở:", config.MODELS_DIR)
    if args.lite:
        print(
            "Gợi ý: đặt SA_LLM_PATH trỏ tới Qwen3-1.7B-Q4_K_M.gguf khi chạy app bằng bản nhẹ."
        )


if __name__ == "__main__":
    main()
