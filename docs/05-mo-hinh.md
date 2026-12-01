# 05 — Model và từ chối

## ModelManager

`use(tên, factory)` giữ khóa. Đúng tên thì dùng lại object đang có, để hỏi liên tiếp không tải lại Qwen. Khác tên thì `close()` model cũ, `gc.collect()`, rồi mới gọi factory. Hai model không cùng tồn tại.

e5 và Qwen đều là model nặng với máy 8 GB. Qt và hệ điều hành đã chiếm một phần RAM.

## Qwen3

`QwenLlama` gọi `create_chat_completion` với `chat_template_kwargs={"enable_thinking": False}`. Nếu bản llama-cpp cũ không nhận tham số đó, gọi lại không kèm kwargs rồi `strip_think` xóa khối `<think>` còn sót. Khối suy nghĩ không phải câu trả lời cho sinh viên.

`n_gpu_layers` mặc định 0. GTX 1650 4 GB đang dùng cho màn hình. Muốn thử GPU thì đặt `STUDY_N_GPU_LAYERS`.

Không có file GGUF: pipeline ghép các đoạn đã tìm và nói rõ chưa có model.

## Hai lớp từ chối

1. Trước chỉ mục và trước LLM. Câu rỗng, hoặc câu có mẫu đòi bỏ hướng dẫn / xem system prompt. Không tốn lần tìm và không tốn model.
2. Sau RRF. Không có đoạn nào thì không gọi LLM. Câu trả lời cố định: không thấy trong tài liệu của sổ. Gọi LLM lúc này dễ bịa trang.

Cả hai lớp đều ghi vào lịch sử để lúc mở lại sổ vẫn thấy vì sao không có câu trả lời nội dung.

Đây chưa phải bộ lọc an toàn đầy đủ. Lớp 1 chỉ bắt vài mẫu chữ. Lớp 2 chỉ biết "có đoạn hay không", không chứng minh câu trả lời suy ra đúng từ đoạn.
