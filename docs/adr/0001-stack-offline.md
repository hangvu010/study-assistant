# ADR 0001 — Giữ stack offline đã chốt

## Bối cảnh

Máy làm bài là Windows 11, 8 GB RAM, card 4 GB, không dùng API trả phí và không bắt Docker.

## Quyết định

Giữ Python 3.12, PySide6, PyMuPDF, python-docx, python-pptx, SQLite FTS5, underthesea, FAISS CPU, multilingual-e5-small, llama-cpp-python với Qwen3-1.7B Q4_K_M.

Không đổi sang dịch vụ nhúng trên mạng, không đổi UI sang web.

## Hệ quả

PyMuPDF là AGPL (có giấy phép thương mại riêng) và underthesea là GPL-3.0. Ứng dụng gọi thư viện, không chép mã nguồn của chúng vào repo. Khi phát hành kèm hai thư viện này phải đọc điều kiện giấy phép. Chi tiết nằm ở `docs/nguon-tham-khao.md`.

Model nặng để ở extra `requirements-models.txt` để `pip install -r requirements.txt` không kéo torch.
