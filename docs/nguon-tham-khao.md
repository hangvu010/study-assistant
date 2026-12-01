# Nguồn tham khảo

Không chép mã AGPL vào repo. Các thư viện dưới đây được gọi qua import.

| Việc | Nguồn | Giấy phép |
| --- | --- | --- |
| RRF, k = 60 | Gordon V. Cormack, Charles L. A. Clarke, Stefan Buettcher. *Reciprocal Rank Fusion outperforms Condorcet and individual Rank Learning Methods.* SIGIR 2009. https://dl.acm.org/doi/10.1145/1571941.1572114 | Công thức trong bài báo. Mã trong repo tự viết. |
| BM25 trong FTS5 | https://www.sqlite.org/fts5.html | Public domain (SQLite) |
| Tokenizer `unicode61` | cùng trang SQLite FTS5 | Public domain |
| Tách từ | https://github.com/undertheseanlp/underthesea | GPL-3.0 |
| PDF | https://github.com/pymupdf/PyMuPDF | AGPL-3.0 hoặc giấy phép thương mại của Artifex. Chỉ gọi API. |
| DOCX | https://github.com/python-openxml/python-docx | MIT |
| PPTX | https://github.com/scanny/python-pptx | MIT |
| FAISS `IndexFlatIP` | https://github.com/facebookresearch/faiss | MIT |
| e5, tiền tố query/passage | https://huggingface.co/intfloat/multilingual-e5-small | MIT |
| Qwen3-1.7B, tắt thinking | https://huggingface.co/Qwen/Qwen3-1.7B và https://qwen.readthedocs.io/en/latest/getting_started/concepts.html | Apache-2.0 (model). File GGUF do người dùng tự tải, không nằm trong repo. |
| llama-cpp-python | https://github.com/abetlen/llama-cpp-python | MIT |
| Giao diện và QPdfView | https://doc.qt.io/qtforpython/ và https://doc.qt.io/qt-6/qpdfview.html | LGPL (Qt / PySide6) |

Ý “một notebook gồm tài liệu và hội thoại, trích dẫn nhảy tới nguồn” là cách dùng quen của NotebookLM (https://notebooklm.google/). Ứng dụng này không dùng dịch vụ đó và không có mã của Google.
