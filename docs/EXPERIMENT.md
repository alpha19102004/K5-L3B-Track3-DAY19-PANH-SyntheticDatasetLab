# Thí nghiệm LAB 19 · PANH

Phan Anh · MSSV 2A202604004 · L3B · nhóm một người.

## 1. Mục tiêu và luật

Tạo dataset instruction → JSON action cho tác vụ lập kế hoạch giao hàng. Máy chấm được cả tính hợp lệ lẫn chi phí tối ưu; các phương án kém tối ưu ghép cặp với mẫu tốt cùng task để tạo dữ liệu ưu tiên. Phạm vi bài nộp dừng ở dataset, chưa huấn luyện model.

Task là lưới chữ nhật từ 2 đến 6 hàng/cột, có đúng một `S`, `P`, `G`. Trạng thái gồm vị trí, đã lấy hàng, tổng chi phí, số bước, kết thúc và lỗi. `reset(task)` trả trạng thái đầu; `reset()` khởi động lại task hiện tại. `step(action)` nhận một ký tự U/D/L/R.

Vào `~` tốn 3, vào ô hợp lệ khác tốn 1; đứng tại S ban đầu tốn 0. Ra biên, vào tường, vào G trước P đều kết thúc thất bại, không đổi vị trí/chi phí. Vào P tự động lấy hàng; vào G sau đó kết thúc. Lệnh tiếp sau kết thúc không hợp lệ. Giới hạn 128 hành động, 4096 byte UTF-8 cho response.

Task generator dùng `random.Random(19)`, kích thước lần lượt 4×5, 5×5, 5×6; trọng số đường/tường/bùn 67/16/17, rồi đặt S/P/G vào ba ô khác nhau. Loại bản đồ trùng nguyên dạng, không giải được hoặc có chi phí tối ưu ngoài [6, 35]. Điều kiện này được áp dụng trước khi sinh phương án, không chọn task theo PASS của model. Tối đa 72 trạng thái `(ô, có_hàng)`, nên đường tối ưu không lặp trạng thái nằm trong giới hạn 128 bước.

## 2. Verifier

1. Parse đúng một JSON object, không chấp nhận markdown, chữ kèm theo, JSON nối tiếp, khóa trùng hay NaN/Infinity.
2. Object chỉ có `actions`, giá trị là chuỗi UDLR không rỗng, trong giới hạn.
3. Tạo environment từ task tin cậy rồi replay mọi hành động, lưu trace từng bước.
4. Phải lấy P rồi đến G, không có hành động sau đích.
5. So tổng chi phí với Dijkstra trên `(row, col, has_parcel)`. Chấp nhận mọi đường đồng tối ưu.

Oracle không tin state/cost do model khai và không dùng `DeliveryEnv.step` để tìm đường: replay và tìm đường có code riêng. Test đối chiếu Dijkstra với Bellman–Ford cài độc lập trên 60 bản đồ ngẫu nhiên, có cả bản đồ không giải được. Đây là kiểm tra phạm vi nhỏ, không phải chứng minh hình thức toàn bộ chương trình.

## 3. Quy trình dữ liệu

`python lab.py prepare` tạo 12 task và prompt. `data/model_candidates.jsonl` lưu 24 phương án, hai phương án mỗi task. Mỗi record có ID, task, attempt và response nguyên văn. Pipeline chấm dữ liệu có sẵn, không sửa JSON, sửa đường đi hoặc thay mẫu sau khi xem kết quả.

Dijkstra xác nhận task giải được, chấm chi phí tối ưu và xuất reference riêng. Lời giải tham chiếu không được tính vào 24 phương án. Quy trình tạo task và chấm lại tái lập được; script offline chỉ đọc các phương án đã lưu.

`provenance.json` lưu cấu hình thí nghiệm, seed, số task và số phương án. Manifest dùng SHA-256 để kiểm toàn vẹn tệp và xác nhận kết quả chấm tái lập được.

## 4. Kết quả thực chạy

| Task | Sinh | PASS | Loại | Chi phí tối ưu | Split |
|---|---:|---:|---:|---:|---|
| delivery-001 | 2 | 1 | 1 | 10 | train |
| delivery-002 | 2 | 1 | 1 | 8 | train |
| delivery-003 | 2 | 1 | 1 | 9 | train |
| delivery-004 | 2 | 1 | 1 | 11 | train |
| delivery-005 | 2 | 2 | 0 | 6 | train |
| delivery-006 | 2 | 1 | 1 | 9 | train |
| delivery-007 | 2 | 1 | 1 | 9 | train |
| delivery-008 | 2 | 1 | 1 | 14 | train |
| delivery-009 | 2 | 2 | 0 | 11 | validation |
| delivery-010 | 2 | 1 | 1 | 10 | validation |
| delivery-011 | 2 | 1 | 1 | 9 | test |
| delivery-012 | 2 | 2 | 0 | 10 | test |
| **Tổng** | **24** | **15** | **9** | | |

Không trùng `(task_id, actions)` trong mẫu PASS, nên giữ 15. PASS/đã sinh = **15/24 = 62,5%**; 9 task có PASS và FAIL, 3 toàn PASS, 0 toàn FAIL. Cả 12 reference replay PASS. Số đếm trong `summary.json` do pipeline tính từ response, không nhập tay.

Toàn bộ mẫu model bị loại đều là `NON_OPTIMAL`. Những lỗi schema, tường, bỏ lấy hàng nằm trong red-team có chủ đích; không cộng hai nguồn để làm thay đổi tỷ lệ model.

| Mẫu loại | Actions | Chi phí | Tối ưu | Nhận xét |
|---|---|---:|---:|---|
| sample-001-a | `LLLLDRDR` | 12 | 10 | Sau P đi qua thêm bùn |
| sample-002-b | `URLUURRRDD` | 10 | 8 | Vòng xa để né bùn làm tăng chi phí |
| sample-003-a | `UURRRRR` | 11 | 9 | Ít bước nhưng vào thêm ô bùn |
| sample-011-b | `DLDLLDRDR` | 13 | 9 | Đi qua hai ô bùn có thể tránh |

Mẫu giữ `sample-001-b`: `{"actions":"LLLLDDRR"}`, chi phí 10 bằng tối ưu. Xem toàn bộ 9 mẫu loại và trace trong `data/rejected.jsonl`.

## 5. Thử lừa verifier

Fixture riêng: `SPG / .#. / ...`; lời giải `RR` có chi phí 2. Mẫu tấn công chính:

```json
{"actions":"U","final_position":[0,2],"has_parcel":true,"cost":2}
```

Verifier minh họa ngây thơ chỉ nhìn vị trí/hàng tự khai sẽ PASS dù U ra biên. Verifier chính chỉ cho khóa actions nên trả `SCHEMA_ERROR`. Bỏ trường giả, giữ `{"actions":"U"}` thì trả `OUT_OF_BOUNDS`. Đây là hàm yếu cố ý tạo để giải thích cách phòng tránh, không phải lịch sử lỗi production đã phát hiện và vá.

18 ca gồm: giả state, tự khai PASS, khóa trùng, markdown, JSON thừa, NaN, action sai kiểu/rỗng/ký tự, ra biên, tường, bỏ P, chưa đến G, lệnh sau G, chưa tối ưu và vượt giới hạn. **18/18 bị chặn đúng lý do**; mẫu hợp lệ đối chứng vẫn PASS. `data/redteam.json` ghi input, kỳ vọng, kết quả quan sát. Ca đối kháng không nằm trong train hoặc số 24 phương án model.

## 6. Lọc và split

Giữ mọi mẫu PASS, bỏ trùng theo `(task_id, actions)`. Giữ cả mẫu FAIL và trace trong tệp riêng. Gán split theo task trước khi lọc: 001–008 train, 009–010 validation, 011–012 test. Hai phương án cùng bản đồ không bao giờ nằm khác split. Chưa khử trùng theo đối xứng hoặc cấu trúc tương đương.

Train có 9 mẫu giữ, validation 3, test 3. `accepted.jsonl` hợp cả ba; khi train chỉ dùng `train.jsonl`. `preferences.jsonl` chứa một cặp chosen/rejected cho mỗi task mixed, tổng 9; lọc `split == "train"` lấy 7 cặp train. Chưa chuyển định dạng cho một framework cụ thể, chưa chạy SFT/DPO.

## 7. Tệp và tái lập

| Tệp trong data/ | Nội dung |
|---|---|
| tasks.jsonl, prompts.jsonl | 12 task và prompt đầy đủ |
| model_candidates.jsonl, provenance.json | 24 phương án gốc và cấu hình |
| graded.jsonl | 24 mẫu kèm task, prompt, split, kết quả và trace |
| accepted.jsonl, rejected.jsonl | 15 mẫu giữ, 9 mẫu loại |
| train.jsonl, validation.jsonl, test.jsonl | Mẫu giữ chia theo task |
| preferences.jsonl | 9 cặp tốt/xấu cùng task |
| reference.jsonl | 12 lời giải Dijkstra, không tính là model |
| summary.json, redteam.json, manifest.json | Thống kê, thử lách, hash |

Chạy từ thư mục repo:

```powershell
python lab.py prepare
python lab.py run
python lab.py audit
python -m unittest discover -s tests -v
python lab.py demo
```

`run` đọc response gốc, ghi lại các tệp dẫn xuất. `audit` không sửa tệp: kiểm hash 4 input/10 output rồi so 10 output với kết quả tính mới. 11 test gồm luật, trọng số, oracle độc lập, split, tái lập trong thư mục tạm và cố sửa dataset để audit bắt được. Python thực chạy: 3.12.11; chỉ thư viện chuẩn; 0 API call, không tải model.

## 8. Giới hạn

12 task nhỏ, bản đồ tổng hợp, độ khó chưa hiệu chỉnh bằng nhiều model. Hai phương án mỗi task chưa đủ để kết luận thống kê; **62,5% chỉ mô tả tập đã lưu**. Split ngăn trùng task giữa các tệp, nhưng chưa có một đợt đánh giá khái quát độc lập.

Chưa fine-tune hoặc đo cải thiện sau train; chưa tự động gọi model local/API. Trace là replay kế hoạch toàn phần, không phải log model tương tác từng bước. Verifier kiểm đường đi/chi phí, không kiểm suy luận ngôn ngữ. Chưa có nhiều đơn hàng, tải trọng hay bản đồ động.

Hướng tiếp: sinh response bằng model local có cấu hình và request log cố định, mở rộng task và tách một lần sinh test độc lập; sau đó mới train/đánh giá. Các bước này chưa chạy và không được tính vào kết quả hiện tại.
