# ADR 0002 — Một model nặng tại một thời điểm

## Bối cảnh

e5-small cộng Qwen3-1.7B Q4 cộng Qt có thể vượt 8 GB khi cả hai model cùng nằm trong RAM. Card 4 GB còn phải vẽ màn hình.

## Quyết định

`ModelManager` thả model cũ trước khi tạo model mới. Luồng nạp và luồng hỏi vẫn tách, nhưng bước embed và bước sinh xếp hàng trên cùng một khóa.

FAISS dựng tạm từ blob SQLite trong lúc giữ khóa store, không giữ chỉ mục dùng chung giữa hai luồng.

## Hệ quả

Hỏi trong lúc đang embed phải chờ khóa. Giao diện vẫn phản hồi. Hỏi liên tiếp cùng một model thì không tải lại.
