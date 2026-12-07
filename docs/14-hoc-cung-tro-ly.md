# 14 — Chế độ "Học cùng trợ lý"

Tab thứ năm. Chọn một tài liệu, (tùy chọn) gõ mục tiêu, bấm **Bắt đầu buổi học**. Trợ lý đi qua bốn pha:

1. **Đo**: rút tối đa 5 ý chính của tài liệu, hỏi một câu trắc nghiệm cho mỗi ý (tối đa 4 câu). Có nút **Không biết**. Không giảng gì trong pha này.
2. **Kế hoạch**: lộ trình các ý, ý tiền đề đứng trước. Ý đã vững (mức nắm vững từ 70%) được bỏ chọn sẵn. Người học tick hoặc bỏ tick rồi bấm **Bắt đầu học**.
3. **Dạy**: từng ý một. Lời giảng 2 đến 4 câu, một ví dụ đời thường, và **cụm căn cứ** chép từ tài liệu. Panel nguồn bên phải tự mở đúng trang PDF và tô cụm đó (dùng lại luồng trích dẫn của tab Hỏi đáp). Sau đó là một câu **Kiểm tra hiểu**. Sai lần đầu thì trợ lý giảng lại một lần theo cách khác, rồi đi tiếp.
4. **Luyện**: các câu quiz và thẻ đã tạo ở tab Quiz/Flashcard mà tới hạn ôn (SM-2), cộng câu đã sai về các ý còn yếu (đảo vị trí lựa chọn). Thẻ thì tự nhớ mặt sau rồi tự chấm: Nhớ rõ / Nhớ nhưng phải nghĩ lâu / Không nhớ.

Cuối buổi: mức nắm vững từng ý.

![Pha Dạy](screenshots/tutor-4-day.png)

## Ai quyết định cái gì

Ý tưởng sư phạm (đo trước khi dạy, lộ trình cho người học duyệt, giảng một bước có nguồn, kiểm tra ngay, luyện xen kẽ) học từ [LearnHarness](https://github.com/amosblomqvist/learnharness) (AGPL-3.0). **Chỉ học ý tưởng**: không chép dòng code hay prompt nào; prompt tự viết bằng tiếng Việt, máy trạng thái tự viết lại gọn cho model 1.7B.

**Code quyết định, model chỉ viết chữ.** `tutor/machine.py` (lớp `Tutor`) chọn pha, ý tiếp theo, khi nào giảng lại, ý nào bỏ qua, mức nắm vững và lịch ôn. Model chỉ được gọi với một việc hẹp, đầu ra bị ép bằng ngữ pháp GBNF:

| Việc | Ngữ pháp | Khóa JSON | Kiểm sau khi nhận |
|---|---|---|---|
| Rút một ý từ một đoạn | `CONCEPT_GBNF` | citation, name, summary, prereq | cụm căn cứ có trong đoạn; tên không phải chữ mẫu; không trùng ý đã có |
| Giảng một ý từ 3 đoạn đánh số | `EXPLAIN_GBNF` | source (1–3), citation, explanation (20–700 ký tự), example | cụm căn cứ có trong đoạn được nêu; ghi nhầm số đoạn thì tìm đoạn đúng |
| Câu đo, câu kiểm tra | `QUIZ_GBNF` (dùng lại của quiz) | citation, question, choices, answer, explanation | như quiz (`docs/11-quiz-the.md`) |

JSON không hợp lệ thì gọi lại một lần (`TRIES = 2`). Vẫn hỏng thì **bỏ và nói rõ** ("Chưa giảng được ý ... có căn cứ, đã bỏ qua"), không bịa.

Đoạn đưa cho lời giảng: đoạn nguồn của ý, rồi các đoạn do tìm kiếm lai (BM25 + e5 + RRF, `RAGPipeline.retrieve`) xếp hạng theo "tên ý. phát biểu", chỉ lấy đoạn của tài liệu đang học. Có mục tiêu thì các đoạn liên quan tới mục tiêu được rút ý trước.

### Cứu cụm căn cứ

Lần đo thật đầu tiên (07/12) **cả 4 lời giảng bị loại**: model viết `"citation": "Nguyên văn: 'Ngăn xếp là một cấu trúc dữ liệu ...'"`, vừa có nhãn vừa bỏ sót chữ "(stack)". `prompts.salvage_citation` bỏ nhãn và dấu nháy; nếu vẫn chưa khớp thì lấy cụm **dài nhất có ít nhất 6 từ liền nhau thật sự có trong đoạn** (6 bằng cửa sổ mà bộ tô PDF dùng). Kết quả luôn là chữ nguyên văn, nên vẫn tô được. Test dùng đúng chuỗi model đã trả.

## Mức nắm vững

Mỗi ý một số từ 0 đến 1 (`mastery.level`). Mỗi câu trả lời kéo số đó 40% về phía kết quả: `level += 0.4 * (1 nếu đúng, 0 nếu sai − level)`. Ba câu đúng liên tiếp từ 0: 0,4 → 0,64 → 0,784. Từ 0,7 trở lên coi là đã vững. Lý do chọn: dễ giải thích, câu mới nặng hơn câu cũ, không cần huấn luyện tham số.

## Lặp lại ngắt quãng: SM-2

Chọn **SM-2** (SuperMemo 2, Wozniak 1990), không chọn Leitner:

- Leitner chỉ có vài hộp; mọi thẻ cùng hộp ôn cùng nhịp. SM-2 giữ cho mỗi câu một **hệ số dễ** riêng, câu khó tự được ôn dày hơn.
- Công thức vài dòng (`tutor/srs.py`), giải thích được khi bảo vệ, là nền của Anki.

Điểm q (0–5) suy từ câu trả lời: đúng 5, thẻ "nhớ nhưng phải nghĩ lâu" 3, sai 1, "Không biết" 0. q < 3: học lại, ôn ngày mai. q ≥ 3: khoảng ôn 1 ngày, rồi 6 ngày, rồi nhân hệ số dễ. Hệ số dễ không dưới 1,3.

Lịch ôn gắn với quiz và thẻ có sẵn: mỗi lần vào pha Luyện, mọi câu của bộ quiz và bộ thẻ **mới nhất** của tài liệu (`study_sets`) chưa có lịch thì được thêm vào `srs_items`, tới hạn ngay hôm đó.

## Bảng SQLite (thêm ở C2)

Tạo bằng `CREATE TABLE IF NOT EXISTS` trong `tutor/store.ensure_schema`, gọi từ `storage/db._migrate`. CSDL cũ chỉ được thêm bảng, không mất dữ liệu (test `test_migration_adds_tutor_tables_to_old_database`). Xoá tài liệu thì mọi bảng dưới đây được dọn theo (`ON DELETE CASCADE`).

| Bảng | Cột chính | Ý nghĩa |
|---|---|---|
| `concepts` | document_id, name, summary, citation, chunk_id, ord | Ý chính, theo tài liệu |
| `concept_edges` | src, dst | src là tiền đề của dst |
| `mastery` | concept_id, level, attempts, correct | Mức nắm vững theo ý (nên theo tài liệu) |
| `srs_items` | study_set_id, item_index, concept_id, ease, interval, reps, due | Lịch SM-2 cho từng câu quiz / thẻ |
| `tutor_sessions` | document_id, goal, phase, plan_json | Pha và lộ trình gần nhất |

Ý đã rút được lưu lại: buổi sau trên cùng tài liệu dùng lại ý cũ, không gọi model rút lại; pha Đo ưu tiên ý có mức nắm vững thấp.

## Luồng và giao diện

- `Tutor` không biết gì về Qt. `AskWorker` (luồng hỏi, cùng luồng với Llama) giữ một `Tutor` và có slot `tutor_start`, `tutor_answer`, `tutor_next`, `tutor_confirm`; trả `tutor_ready(snapshot)` và `tutor_step("Đang soạn câu hỏi")`. Mỗi lần gọi model giữ khóa `ModelManager.hold()` riêng, `max_tokens = 700`.
- `ui/tutor_pane.py` chỉ vẽ snapshot: thanh pha (Đo · Kế hoạch · Dạy · Luyện), trang bắt đầu, trang câu hỏi (kèm lời giảng ở pha Dạy), trang lộ trình (QCheckBox), trang kết thúc. Màu và cỡ chữ lấy từ token qua QSS (`Phase`, `PhaseActive`, `Question`); icon `graduation-cap`, `book-open`.
- Lúc model đang viết, tab hiện trạng thái đang tải với bước hiện tại. Chọn tài liệu khác trong lúc chờ thì kết quả trả về bị bỏ qua, tab về trang bắt đầu.
- Không hiện chữ chạy dần (streaming) ở chế độ này: đầu ra là JSON bị ép ngữ pháp, hiện từng phần JSON không giúp người học. Thay vào đó hiện tên bước đang làm.

## Số đo thật

Xem CHANGELOG mục 07/12 và `eval/results/tutor_<tên máy>.json` (tạo bằng `python scripts/bench_tutor.py`). Ảnh: `python scripts/tutor_shots.py` (model thật, chụp từng pha vào `docs/screenshots/tutor-*.png`, thời gian vào `tutor-report.json`).

## Giới hạn đã biết

- Mỗi bước có model mất khoảng 50 giây trên CPU của máy box (mở đầu buổi 2–3 phút). Trên GPU Vulkan của máy Windows chưa đo.
- Đóng app giữa buổi thì lần sau bắt đầu lại từ pha Đo (mức nắm vững, ý và lịch ôn vẫn giữ). Chưa khôi phục đúng câu đang làm.
- Câu luyện cho ý còn yếu là câu đã sai, đảo vị trí lựa chọn, chưa phải câu mới khác hẳn.
- Lời giảng lại khi sai chưa đọc "người học đang nghĩ gì" (chưa có ô nghĩ thành lời như LearnHarness); chỉ dặn model giảng cách khác, ngắn hơn.
- Tab này chưa có nút Hủy riêng (nút Hủy nằm ở tab Hỏi đáp). Máy trạng thái đã hỗ trợ dừng giữa hai lần gọi model (`stop`).
- Ý tiền đề chỉ có khi model điền `prereq` trùng tên một ý đã rút. Tài liệu mẫu thường không có cạnh nào.
- Câu quiz/thẻ trong `srs_items` chưa gắn `concept_id` (cột có sẵn, để trống); trả lời bài luyện từ quiz/thẻ chỉ cập nhật lịch ôn, không đổi mức nắm vững.
