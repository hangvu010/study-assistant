# ADR 0003 — page_start bỏ qua phần gối

## Bối cảnh

Đoạn sau lấy 60 tiếng cuối của đoạn trước để câu bị cắt còn ngữ cảnh. Nếu `page_start` là trang của tiếng đầu đoạn, 60 tiếng đó có thể nằm ở trang trước và trích dẫn mở nhầm trang.

## Quyết định

`page_start` là trang của tiếng đầu tiên sau phần gối. Đoạn đầu file không có gối nên lấy tiếng đầu. `text` vẫn chứa phần gối. `page_end` là trang của tiếng cuối.

## Hệ quả

Bấm trích dẫn mở trang nơi nội dung mới bắt đầu, không mở trang chỉ vì vài tiếng gối. Ca kiểm tra: 50 tiếng trang 1, 50 tiếng trang 2, cửa sổ 60, gối 20. Đoạn sau chứa tiếng `a40` của trang 1 nhưng `page_start` là 2.
