# 11 — Quiz và flashcard

Nút "Tạo quiz" (mặc định 4 câu) và "Tạo thẻ" (mặc định 6 thẻ) lấy mục từ **toàn bộ** các đoạn của tài liệu đang chọn, rải đều từ đầu tới cuối.

## Cách sinh (từ 06/12/2026)

Lần đầu (01/12) app đưa 8 đoạn đầu cho model và xin một lúc cả bộ. Model 1.7B hay ra thiếu: xin 4 câu thường chỉ giữ được 1 đến 3 câu bám tài liệu. Cách mới:

1. `spread_order`: chọn N đoạn cách đều nhau trong tài liệu, rồi tới các đoạn còn lại.
2. Mỗi lần gọi model chỉ xin **một** mục từ **một** đoạn. Prompt có đoạn đó, nhắc "chỉ dùng nội dung trong đoạn", và danh sách các mục đã có để khỏi lặp.
3. **Ngữ pháp GBNF** (`QUIZ_GBNF`, `CARD_GBNF` trong `study/quiz.py`, nạp qua `LlamaGrammar`) ép đầu ra là JSON đúng lược đồ: khóa theo thứ tự `citation`, `question`, `choices` (đúng 4), `answer` (0–3), `explanation`. `citation` đứng đầu để model chép một cụm có thật rồi mới đặt câu hỏi quanh nó. Thẻ: `citation`, `front`, `back`. Nhờ ngữ pháp, JSON hỏng không còn xảy ra.
4. Kiểm từng mục: `citation` ít nhất 8 ký tự và nằm nguyên văn trong **chính đoạn được hỏi**; bỏ mục còn chữ mẫu ("câu hỏi", "a", "<...>"); bỏ câu có hai lựa chọn trùng; bỏ nhãn "A." đầu lựa chọn.
5. Bỏ mục trùng mục đã có (cùng câu sau khi bỏ dấu câu, hoặc chung trên 80% số từ).
6. Lặp tới khi đủ N hoặc chạm trần `3N + 2` lần gọi model (`ATTEMPTS_PER_ITEM`). Tài liệu ít đoạn hơn N thì mỗi đoạn được hỏi nhiều lần. Lần hỏi thứ hai trở đi về cùng một đoạn, prompt chỉ rõ một câu của đoạn để model hỏi về ý đó (`sentences_of`): đo ngày 06/12 cho thấy model hay lặp đúng câu hỏi cũ dù đã được dặn đừng lặp.
7. Dừng sớm khi liên tiếp `max(6, số đoạn + 2)` lần gọi không thêm được mục mới: tài liệu đã cạn ý, đốt thêm thời gian cũng không có thêm mục.
8. Với quiz, app xáo thứ tự lựa chọn (xáo cố định theo câu) vì model hay đặt đáp án đúng ở vị trí 0.

Kết quả có thể ít hơn N nếu chạm trần. App báo đúng số mục có, không bù bằng mục kém chất lượng. Số đo thật trên tài liệu mẫu nằm ở CHANGELOG và `eval/results/study_<tên máy>.json` (tạo bằng `python scripts/bench_study.py`).

## Giao diện

Mỗi mục có thể bấm Hủy giữa chừng (trả về phần đã sinh, không lưu). Tab Quiz hoặc Flashcard hiện "Đã có k/N câu" khi đang chạy. Khóa model chỉ giữ trong từng lần gọi, nên luồng nạp tài liệu vẫn chen vào được giữa hai lần gọi.

Bộ hợp lệ ghi vào `study_sets`. Chọn lại tài liệu thì quiz và thẻ đã lưu hiện ra. Quiz bấm đáp án để chấm điểm, thẻ bấm "Lật thẻ" để xem mặt sau.

Việc sinh chữ chạy trên `AskWorker`.
