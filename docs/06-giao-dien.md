# 06 — Giao diện

Cửa sổ PySide6 có ba cột: sổ và tài liệu, hội thoại, nguồn.

Trạng thái trống:

- Chưa có sổ: dòng trạng thái bảo bấm Tạo sổ.
- Sổ chưa có tài liệu: danh sách ghi một dòng nhắc.
- Chưa có câu hỏi: vùng chat nhắc hỏi theo tài liệu đã nạp.

Trạng thái việc:

- `Đang nạp tài liệu` và `Đang trả lời` hiện riêng, có thể cùng lúc.
- Lỗi nạp hoặc lỗi hỏi ghi vào dòng trạng thái, không làm tắt cửa sổ.
- Nút Hỏi không bị khóa chỉ vì đang nạp. Nút Hủy gọi `cancel()` trên cả hai `CancelToken`.

`IngestWorker` và `AskWorker` là hai lớp `QThread`. Chúng gọi `IngestJob` / `AskJob`. Phần lớn logic nằm ở job, để test không cần mở cửa sổ. Test giao diện kiểm tra `QPdfView` nhảy trang, nút Hủy bật cờ, và nút Hỏi vẫn bật khi cờ nạp đang chạy.

## Mở nguồn

PDF: `PdfPane.open_at` tải file và `pageNavigator().jump(trang - 1, ...)`.

DOCX/PPTX: ô chữ bên cạnh hiện nhãn và đoạn trích. `QPdfView` không mở được các định dạng đó.

## Hội thoại

Chọn sổ thì `list_messages` vẽ lại. Mỗi trích dẫn là một nút. Bấm nút gọi `open_citation`. Prompt của lần hỏi sau nhận tối đa 4 tin gần nhất, mỗi tin cắt 500 ký tự, vì cửa sổ Qwen nhỏ.
