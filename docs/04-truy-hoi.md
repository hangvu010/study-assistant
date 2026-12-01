# 04 — Truy hồi

## BM25

Câu hỏi đi qua cùng `segment` rồi ghép bằng `OR`, mỗi token trong ngoặc kép. AND mặc định của FTS5 dễ ra rỗng với câu hỏi thiếu từ, rồi lớp từ chối thứ hai tưởng là tài liệu không có gì.

`bm25()` của FTS5 càng nhỏ càng đúng (số âm). `ORDER BY bm25(chunks_fts)` nên id đứng trước là tốt hơn. Hạng này, không phải điểm thô, được đưa vào RRF.

## Vector

`intfloat/multilingual-e5-small` trên CPU. Câu hỏi thêm tiền tố `query: `, đoạn thêm `passage: `. Model card của e5 yêu cầu tiền tố này. Vector chuẩn hóa, tìm bằng `IndexFlatIP` (tích vô hướng trên vector đơn vị là cosine).

Test không tải e5. `HashEmbedder` chỉ để kiểm tra đường đi, không dùng khi chấm điểm thật.

## RRF

Với mỗi danh sách id đã xếp hạng:

```
điểm(id) += 1 / (60 + hạng)
```

`60` là hằng số trong bài Cormack, Clarke, Buettcher, SIGIR 2009. Lấy tối đa 4 id điểm cao nhất đưa vào prompt. Nhiều hơn dễ tràn cửa sổ của model 1.7B (`n_ctx` 2048).

Nếu chỉ có BM25 (chưa có vector), RRF nhận một danh sách và giữ nguyên thứ tự.

## Trích dẫn

Id sau RRF được đọc lại từ bảng `chunks` và `documents`. `Citation.page` là `page_start`. Model có viết "trang 99" cũng không đổi số này.
