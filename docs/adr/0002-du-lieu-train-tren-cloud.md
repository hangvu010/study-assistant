# ADR 0002: Được dùng giáo trình để train trên Kaggle/Colab trong lúc phát triển (đóng rủi ro R09)

- Ngày: 25/11/2026. Trạng thái: đã chốt bởi Vũ Hà.

## Bối cảnh
Quy tắc "không đưa dữ liệu cá nhân hay tài liệu có bản quyền lên cloud" mâu thuẫn với việc fine-tune embedding trên Colab/Kaggle (R09 trong `05-rui-ro.md`).

## Quyết định (lời Vũ Hà, tóm tắt)
Quy tắc trên **chỉ áp dụng cho app hoàn chỉnh mà người dùng cuối chạy offline**. Trong quá trình phát triển, giáo trình và tài liệu học tập được dùng để train trên **Kaggle (nơi chính, công bố hạn mức 30 giờ GPU/tuần)** hoặc Colab.

## Hệ quả
- `06-chien-luoc-train.md`: thí nghiệm chính chạy trên Kaggle; máy GTX 1650 là phương án dự phòng.
- App cuối vẫn không gửi gì lên mạng; model đã train được tải về `models/` và chạy offline.
- Vẫn giữ: không commit giáo trình có bản quyền lên GitHub công khai; token HF/Kaggle để trong Secrets, không ghi vào notebook.
