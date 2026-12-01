# 08 — Khung chat

Một `QTextBrowser` (`ui/chat_view.py`) vẽ cả hội thoại. Không có ô câu trả lời thứ hai, nên câu không hiện hai lần.

Mỗi lượt là một bong bóng. Chữ đi qua `QTextDocument.setMarkdown` rồi lấy phần thân HTML. Câu người dùng cũng đi qua Markdown để dấu `<` không làm vỡ bố cục.

Danh sách trích dẫn và trang PDF nằm dưới khung. Nhãn là tên file cộng `trang N`, `slide N`, hoặc mục/đoạn. Mã chunk chỉ trong tooltip. Danh sách và ô chữ xuống dòng, không có thanh ngang.

Khi đang sinh, token nối vào bong bóng trợ lý. Hết câu thì thay bằng bản đã kiểm tra trích dẫn nếu SQLite đã ghi lượt đó, và thêm dòng thời gian tới token đầu cùng tổng thời gian. Hủy thì bong bóng là "Đã hủy." và lượt đó không ghi vào SQLite.
