"""Sinh PDF tiếng Việt dùng cho test. Nội dung do nhóm tự viết, KHÔNG lấy từ giáo trình có bản quyền.

Chạy:  python tests/fixtures/make_fixtures.py
Kết quả: vi_sample.pdf (4 trang, cấu trúc dữ liệu) và vi_bio.pdf (1 trang, sinh học).
Mỗi trang có tiêu đề đầu trang và số trang ở chân trang giống nhau, để kiểm tra bước bỏ header/footer.
"""
from pathlib import Path

import pymupdf

HERE = Path(__file__).parent
FONT_CANDIDATES = [
    "C:/Windows/Fonts/arial.ttf",                          # Windows
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",     # Linux
    "/Library/Fonts/Arial Unicode.ttf",                    # macOS
]

SAMPLE_PAGES = [
    ("Chương 1. Ngăn xếp", [
        "Ngăn xếp (stack) là một cấu trúc dữ liệu tuyến tính hoạt động theo nguyên tắc vào sau ra trước, viết tắt là LIFO. Phần tử được thêm vào cuối cùng sẽ là phần tử được lấy ra đầu tiên, giống như một chồng đĩa trong bếp: muốn lấy chiếc đĩa ở dưới thì phải nhấc các chiếc ở trên ra trước.",
        "Ngăn xếp có hai thao tác chính. Thao tác push đặt một phần tử lên đỉnh ngăn xếp. Thao tác pop lấy phần tử ở đỉnh ra và trả về giá trị của nó. Ngoài ra thao tác peek cho xem phần tử ở đỉnh mà không lấy ra. Cả ba thao tác đều có độ phức tạp thời gian O(1) vì chỉ làm việc với đỉnh.",
        "Ngăn xếp có nhiều ứng dụng thực tế. Trình biên dịch dùng ngăn xếp để kiểm tra các dấu ngoặc có được đóng mở đúng cặp hay không. Trình soạn thảo văn bản dùng ngăn xếp để cài đặt chức năng hoàn tác (undo): mỗi thao tác chỉnh sửa được đẩy vào ngăn xếp, khi người dùng bấm hoàn tác thì thao tác gần nhất được lấy ra và đảo ngược.",
        "Khi một hàm gọi đệ quy quá nhiều lần mà không có điểm dừng, vùng nhớ ngăn xếp lời gọi hàm sẽ bị đầy. Hiện tượng này gọi là tràn ngăn xếp (stack overflow) và làm chương trình bị dừng đột ngột.",
    ]),
    ("Chương 2. Hàng đợi", [
        "Hàng đợi (queue) là cấu trúc dữ liệu hoạt động theo nguyên tắc vào trước ra trước, viết tắt là FIFO. Phần tử nào được thêm vào trước thì được lấy ra trước, giống như người xếp hàng mua vé ở rạp chiếu phim.",
        "Hai thao tác cơ bản của hàng đợi là enqueue để thêm phần tử vào cuối hàng và dequeue để lấy phần tử ở đầu hàng ra. Nếu cài đặt hàng đợi bằng mảng thông thường thì sau nhiều lần lấy ra, phía đầu mảng sẽ bị bỏ trống và lãng phí bộ nhớ.",
        "Để khắc phục điều đó, người ta dùng hàng đợi vòng. Hàng đợi vòng dùng một mảng có kích thước cố định cùng hai chỉ số đầu và cuối. Khi chỉ số cuối chạy tới hết mảng, nó quay vòng trở lại vị trí số 0 nếu vị trí đó còn trống, nhờ phép chia lấy dư cho kích thước mảng.",
        "Hàng đợi được dùng trong hàng đợi in của máy in văn phòng, trong việc lập lịch tiến trình của hệ điều hành và trong thuật toán duyệt đồ thị theo chiều rộng (BFS).",
    ]),
    ("Chương 3. Tìm kiếm nhị phân", [
        "Tìm kiếm nhị phân là thuật toán tìm một giá trị trong mảng. Điều kiện bắt buộc để áp dụng tìm kiếm nhị phân là mảng phải được sắp xếp theo thứ tự trước khi tìm. Nếu mảng chưa được sắp xếp thì phải dùng tìm kiếm tuần tự.",
        "Ý tưởng của thuật toán là so sánh giá trị cần tìm với phần tử ở giữa đoạn đang xét. Nếu bằng nhau thì dừng. Nếu giá trị cần tìm nhỏ hơn thì chỉ cần tìm tiếp ở nửa bên trái, ngược lại thì tìm ở nửa bên phải. Sau mỗi bước, phạm vi tìm kiếm giảm đi một nửa.",
        "Vì phạm vi bị chia đôi sau mỗi lần so sánh nên độ phức tạp thời gian của tìm kiếm nhị phân là O(log n). Ví dụ, với mảng đã sắp xếp gồm 1024 phần tử, thuật toán chỉ cần khoảng 10 lần chia đôi để xác định giá trị có trong mảng hay không, trong khi tìm kiếm tuần tự có thể phải xét cả 1024 phần tử.",
    ]),
    ("Chương 4. Sắp xếp nổi bọt và sắp xếp nhanh", [
        "Sắp xếp nổi bọt (bubble sort) lặp đi lặp lại việc so sánh hai phần tử đứng cạnh nhau và đổi chỗ nếu chúng sai thứ tự. Sau mỗi lượt, phần tử lớn nhất còn lại sẽ nổi lên cuối mảng giống như bọt khí nổi lên mặt nước. Thuật toán này dễ cài đặt nhưng có độ phức tạp thời gian O(n^2), nên chỉ phù hợp với mảng nhỏ.",
        "Sắp xếp nhanh (quick sort) áp dụng chiến lược chia để trị. Thuật toán chọn một phần tử làm chốt (pivot), sau đó phân hoạch mảng sao cho các phần tử nhỏ hơn chốt nằm bên trái và các phần tử lớn hơn chốt nằm bên phải. Tiếp theo, thuật toán gọi đệ quy để sắp xếp hai phần đó.",
        "Trong trường hợp trung bình, sắp xếp nhanh có độ phức tạp O(n log n). Trường hợp xấu nhất xảy ra khi phần tử chốt luôn là phần tử nhỏ nhất hoặc lớn nhất, chẳng hạn khi chọn phần tử đầu tiên làm chốt cho một mảng đã sắp xếp sẵn; khi đó độ phức tạp tăng lên O(n^2). Chọn chốt ngẫu nhiên giúp tránh trường hợp này.",
    ]),
]

BIO_PAGES = [
    ("Bài 1. Quang hợp ở thực vật", [
        "Quang hợp là quá trình cây xanh sử dụng năng lượng ánh sáng mặt trời để biến khí cacbonic và nước thành đường glucose, đồng thời giải phóng khí oxi. Quá trình này diễn ra chủ yếu ở lá cây, bên trong bào quan gọi là lục lạp.",
        "Lục lạp chứa sắc tố diệp lục có màu xanh lục. Diệp lục hấp thụ mạnh ánh sáng đỏ và ánh sáng xanh tím, vì thế lá cây có màu xanh.",
    ]),
]


def _font() -> str:
    for f in FONT_CANDIDATES:
        if Path(f).exists():
            return f
    raise FileNotFoundError("Không tìm thấy font hỗ trợ tiếng Việt")


def make_pdf(path: Path, pages, header: str) -> None:
    font = _font()
    doc = pymupdf.open()
    for number, (title, paragraphs) in enumerate(pages, 1):
        page = doc.new_page(width=595, height=842)  # khổ A4
        page.insert_font(fontname="vi", fontfile=font)
        page.insert_text((50, 40), header, fontname="vi", fontsize=9)
        y = 80
        page.insert_text((50, y), title, fontname="vi", fontsize=16)
        y += 30
        for para in paragraphs:
            rect = pymupdf.Rect(50, y, 545, y + 200)
            rest = page.insert_textbox(rect, para, fontname="vi", fontsize=11, lineheight=1.4)
            used = 200 - rest  # insert_textbox trả về khoảng trống còn lại
            y += used + 14
        page.insert_text((280, 815), f"Trang {number}", fontname="vi", fontsize=9)
    doc.save(str(path))
    doc.close()


if __name__ == "__main__":
    make_pdf(HERE / "vi_sample.pdf", SAMPLE_PAGES, "Bài giảng Cấu trúc dữ liệu – tài liệu mẫu tự soạn")
    make_pdf(HERE / "vi_bio.pdf", BIO_PAGES, "Sinh học 11 – tài liệu mẫu tự soạn")
    print("Đã tạo vi_sample.pdf và vi_bio.pdf")
