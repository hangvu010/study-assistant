"""Tách từ tiếng Việt cho tìm kiếm BM25.

VÌ SAO cần tách từ: tiếng Việt viết cách nhau theo âm tiết, nhưng nghĩa nằm ở từ.
"học sinh" là 1 từ; nếu tìm theo âm tiết thì "học" và "sinh" khớp lung tung
(sinh học, học phí...). underthesea nối âm tiết thành từ: "học_sinh".
"""
import re

from underthesea import word_tokenize

# Từ quá phổ biến, có trong gần như mọi câu -> không giúp phân biệt đoạn nào liên quan.
# Danh sách cố ý ngắn để dễ giải thích; chỉ dùng cho câu hỏi, không xoá khỏi tài liệu.
STOPWORDS = {
    "là", "gì", "của", "và", "có", "các", "những", "được", "cho", "trong", "một", "như",
    "nào", "thế_nào", "bao_nhiêu", "không", "với", "này", "đó", "thì", "mà", "ở", "về",
    "hãy", "cho_biết", "tại_sao", "vì_sao", "bằng", "để", "khi", "theo", "gồm", "những_gì",
}


def segment(text: str) -> str:
    """'Thuật toán sắp xếp' -> 'thuật_toán sắp_xếp' (chữ thường, giữ dấu)."""
    return word_tokenize(text, format="text").lower()


def to_fts_query(question: str) -> str:
    """Biến câu hỏi thành câu truy vấn FTS5 an toàn: "từ_1" OR "từ_2" ...

    VÌ SAO bọc mỗi từ trong ngoặc kép: FTS5 coi các ký tự như * ( ) " - : là cú pháp.
    Người dùng gõ "C++ là gì?" mà không xử lý thì SQLite báo lỗi cú pháp.
    Ở đây ta chỉ giữ chữ, số và dấu _, rồi bọc từng từ trong "...".
    VÌ SAO dùng OR: đoạn chứa càng nhiều từ của câu hỏi thì điểm BM25 càng cao,
    nhưng thiếu vài từ vẫn tìm thấy.
    """
    words = []
    for w in segment(question).split():
        w = re.sub(r"[^\w]", "", w)  # \w = chữ (kể cả có dấu), số và _
        w = w.strip("_")
        if w and w not in STOPWORDS and w not in words:
            words.append(w)
    return " OR ".join(f'"{w}"' for w in words)
