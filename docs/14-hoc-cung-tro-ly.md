# 14 — Chế độ "Học cùng trợ lý"

Tab thứ năm. Chọn một tài liệu, (tùy chọn) gõ mục tiêu, bấm **Bắt đầu buổi học**. Trợ lý đi qua bốn pha:

1. **Đo**: rút tối đa 5 ý chính của tài liệu, hỏi một câu trắc nghiệm cho mỗi ý (tối đa 4 câu). Có nút **Không biết**. Không giảng gì trong pha này.
2. **Kế hoạch**: lộ trình các ý, ý tiền đề đứng trước. Ý đã vững (mức nắm vững từ 70%) được bỏ chọn sẵn. Người học tick hoặc bỏ tick rồi bấm **Bắt đầu học**.
3. **Dạy**: từng ý một. Lời giảng 2 đến 4 câu, một ví dụ đời thường, và **cụm căn cứ** chép từ tài liệu. Panel nguồn bên phải tự mở đúng trang PDF và tô cụm đó (dùng lại luồng trích dẫn của tab Hỏi đáp). Sau đó là một câu **Kiểm tra hiểu**. Sai lần đầu thì trợ lý giảng lại một lần theo cách khác, rồi đi tiếp.
4. **Luyện**: các câu quiz và thẻ đã tạo ở tab Quiz/Flashcard mà tới hạn ôn (SM-2), cộng một câu **mới** do model soạn cho mỗi ý còn yếu (xem mục "Câu luyện mới"). Thẻ thì tự nhớ mặt sau rồi tự chấm: Nhớ rõ / Nhớ nhưng phải nghĩ lâu / Không nhớ.

Cuối buổi: mức nắm vững từng ý.

## Phần thêm ở C3 (07/12/2026)

### Nút Hủy và hoàn tác

Khi trợ lý đang soạn (bắt đầu buổi, duyệt lộ trình, bấm Tiếp), nút **Hủy** hiện cạnh nút Bắt đầu. Nó đặt cờ dừng của luồng nền; máy trạng thái kiểm cờ giữa hai lần gọi model. Lần gọi đang chạy (vài giây tới vài chục giây) không ngắt được giữa chừng, nên bấm Hủy thì nút tắt và status báo "Đang hủy" tới khi lần đó xong.

Các thao tác dài (`start`, `next`, `confirm_plan`) chạy trong `_transaction`: chụp trạng thái trước, và nếu bị hủy thì **hoàn tác toàn bộ trong bộ nhớ, không ghi gì xuống buổi học đã lưu**, kể cả danh sách ý rút dở dang ở `start`. Giao diện nhận lại đúng snapshot trước khi bấm, kèm thông báo "Đã hủy" (về trang bắt đầu nếu đang bắt đầu buổi). Bấm lại thì chạy bình thường.

### Tiếp tục buổi học sau khi mở lại app

Mỗi bước (sau `start`, `answer`, `next`, `confirm_plan`) máy ghi vào `tutor_sessions`: `phase`, `concept_id` (ý đang dạy), `pending_json` (câu đang chờ), và `state_json` (toàn bộ trạng thái: lộ trình, hàng đợi ý, các câu và chỉ số câu hiện tại, lời giảng, kết quả vừa chấm, ý yếu, câu đã hỏi, chữ nghĩ thành lời, bản `Review` SM-2 của từng câu). Chọn lại tài liệu thì trang bắt đầu hiện "Buổi trước dừng ở pha Dạy, ý ..., đang chờ câu ..." và nút **Tiếp tục buổi học trước**. Bấm thì `Tutor.resume` khôi phục đúng pha, câu, lời giảng và kết quả, **không gọi model**. Buổi đã xong (`done`), buổi lưu từ bản C2 (chưa có `state_json`), hoặc buổi có ý đã bị xoá khỏi CSDL thì không khôi phục, app nói rõ lý do. Migration thêm ba cột bằng `ALTER TABLE` có kiểm tra, dòng cũ giữ nguyên.

### Bài luyện từ quiz và thẻ đổi mức nắm vững

`srs_items.concept_id` (cột đã có từ C2 nhưng trống) giờ được điền bởi `store.link_concepts` mỗi lần `sync_srs`, kể cả gắn bù cho dòng tạo trước khi có ý. Câu có `citation` nằm trong đoạn nào thì lấy ý của đoạn đó (đoạn có nhiều ý: ý chung nhiều từ nhất, ít nhất một từ). Không ý nào thuộc đoạn đó thì chọn ý chung từ nhiều nhất toàn tài liệu, nhưng phải chung từ 30% tập từ ngắn hơn (`MIN_OVERLAP`); không đạt thì để trống, bài đó chỉ đổi lịch ôn. Không đoán bừa để khỏi làm sai mức nắm vững. Migration: CSDL không có cột thì thêm cột.

### Câu luyện mới cho ý yếu

Mỗi ý yếu (sai trong buổi) được model soạn một câu **mới** ở đoạn nguồn của ý đó, qua đúng đường của quiz: `QUIZ_GBNF`, kiểm cụm căn cứ nguyên văn trong đoạn, bộ lọc trùng `similar` so với mọi câu đã hỏi về ý đó và các câu đã có trong bài luyện; câu hỏi tập trung vào một câu khác của đoạn (`sentences_of`). Chỉ khi model không soạn được câu hợp lệ mới dùng lại câu đã sai với lựa chọn đảo vị trí, và giao diện báo "đã dùng lại câu cũ" (không âm thầm). Mỗi câu mới tốn thêm một lần gọi model lúc vào pha Luyện (vài chục giây trên CPU box); hủy giữa lúc đó thì về đúng câu kiểm tra cuối.

### Ô "nghĩ thành lời"

Ở pha Dạy, trên câu kiểm tra có ô **Nghĩ thành lời** (không bắt buộc). Chữ trong ô được gửi cùng câu trả lời. Đúng thì bỏ qua. Sai (hoặc "Không biết") thì lần giảng lại có thêm vào prompt: cách hiểu người học viết (đã gộp khoảng trắng, bỏ ký tự điều khiển, cắt 400 ký tự), lựa chọn sai họ vừa bấm, và yêu cầu "nói rõ chỗ nào chưa đúng theo các đoạn và sửa lại". Vẫn qua `EXPLAIN_GBNF` và vẫn bị loại nếu cụm căn cứ không nằm nguyên văn trong đoạn: chữ người học không phải nguồn sự thật. Dùng xong thì xoá; ô trống lại cho ý sau. Chữ này được lưu trong `state_json` nên cũng khôi phục được.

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
| `srs_items` | study_set_id, item_index, concept_id, ease, interval, reps, due | Lịch SM-2 cho từng câu quiz / thẻ; `concept_id` gắn từ C3 |
| `tutor_sessions` | document_id, goal, phase, plan_json, concept_id, pending_json, state_json | Buổi học dở để khôi phục (C3) |

Ý đã rút được lưu lại: buổi sau trên cùng tài liệu dùng lại ý cũ, không gọi model rút lại; pha Đo ưu tiên ý có mức nắm vững thấp.

## Luồng và giao diện

- `Tutor` không biết gì về Qt. `AskWorker` (luồng hỏi, cùng luồng với Llama) giữ một `Tutor` và có slot `tutor_start`, `tutor_answer(choice, thought)`, `tutor_next`, `tutor_confirm`, `tutor_resume`; trả `tutor_ready(snapshot)` và `tutor_step("Đang soạn câu hỏi")`. Mỗi lần gọi model giữ khóa `ModelManager.hold()` riêng, `max_tokens = 700`.
- `ui/tutor_pane.py` chỉ vẽ snapshot: thanh pha (Đo · Kế hoạch · Dạy · Luyện), trang bắt đầu, trang câu hỏi (kèm lời giảng ở pha Dạy), trang lộ trình (QCheckBox), trang kết thúc. Màu và cỡ chữ lấy từ token qua QSS (`Phase`, `PhaseActive`, `Question`); icon `graduation-cap`, `book-open`.
- Lúc model đang viết, tab hiện trạng thái đang tải với bước hiện tại. Chọn tài liệu khác trong lúc chờ thì kết quả trả về bị bỏ qua, tab về trang bắt đầu.
- Không hiện chữ chạy dần (streaming) ở chế độ này: đầu ra là JSON bị ép ngữ pháp, hiện từng phần JSON không giúp người học. Thay vào đó hiện tên bước đang làm.

## Số đo thật

Xem CHANGELOG mục 07/12 và `eval/results/tutor_<tên máy>.json` (tạo bằng `python scripts/bench_tutor.py`). Ảnh buổi học C2: `python scripts/tutor_shots.py` (model thật, `docs/screenshots/tutor-*.png`, `tutor-report.json`). Ảnh phần mới C3: `python scripts/tutor_c3_ui_shots.py` (cửa sổ thật, model giả; `tutor-c3-*.png`, `tutor-c3-ui-report.json`). Cùng kịch bản với model thật: `scripts/tutor_c3_shots.py` (cần máy rảnh; lần 07–08/12 bị kernel giết vì hết RAM, chưa có số đo model thật cho C3).

## Giới hạn đã biết

- Mỗi bước có model mất khoảng 40 đến 90 giây trên CPU của máy box (mở đầu buổi 2–4 phút), và chậm hơn nhiều khi máy bận (xem CHANGELOG 07/12 mục chậm test). Trên GPU Vulkan của máy Windows chưa đo.
- Hủy không ngắt được lần gọi model đang chạy, chỉ chặn lần gọi sau; nếu bấm Hủy đúng lúc worker vừa bắt đầu thao tác, cờ bị xoá và thao tác chạy tới cùng.
- Lời giảng lại nhắm vào chỗ hiểu sai chỉ tốt bằng khả năng của model 1.7B: model có thể bỏ qua đoạn chữ người học. Prompt và ràng buộc căn cứ có test bằng model giả; chất lượng sửa đúng chỗ chưa có số đo (xem CHANGELOG cho một lần chạy thật).
- Gắn câu quiz/thẻ vào ý dựa trên đoạn chứa `citation` và từ chung; câu không gắn được thì không đổi mức nắm vững.
- Mỗi ý yếu chỉ sinh một câu luyện mới; hết thì không sinh thêm trong cùng buổi.
- Ý tiền đề chỉ có khi model điền `prereq` trùng tên một ý đã rút và đoạn của ý đó nhắc tên ý kia. Tài liệu mẫu thường không có cạnh nào.
- Khôi phục buổi học: chỉ giữ một buổi dở cho mỗi tài liệu; bắt đầu buổi mới thì buổi cũ bị thay.
