# LAB 19 · Dataset giao hàng có verifier

**Nhóm PANH · L3B · Phan Anh · MSSV 2A202604004 · 1 thành viên.**

## Bài toán và cách chấm

Model tìm đường từ `S`, lấy hàng tại `P`, rồi đến `G` với **tổng chi phí nhỏ nhất**. `#` là tường; vào `~` tốn 3, vào ô khác tốn 1. Chỉ đi `U/D/L/R`, không được vào `G` trước khi lấy hàng. Output: `{"actions":"LLLLDDRR"}`.

[Environment](delivery_lab/environment.py) có `reset/step`, trạng thái và giới hạn 128 bước. [Verifier](delivery_lab/verifier.py) kiểm JSON/schema, từ chối khóa trùng/trường thừa, replay từng bước và so chi phí với Dijkstra trên trạng thái `(hàng, cột, đã_lấy_hàng)`. Verifier tự tính trạng thái, không tin cost/reward do model khai.

## Chạy lại

**Python 3.10+**, thư viện chuẩn; đã chạy bằng **3.12.11**. Không cần API key, GPU hay cài gói:

```powershell
python lab.py run
python lab.py audit
python -m unittest discover -s tests -v
```

`run` chấm lại phản hồi đã lưu và xuất dataset; `audit` kiểm SHA-256 và tính lại kết quả. `python lab.py prepare` tái tạo task/prompt từ seed 19; `python lab.py demo` minh họa `reset/step` bằng lời giải tham chiếu.

## Kết quả thực chạy

| Chỉ số | Kết quả |
|---|---:|
| Task / phương án mỗi task | 12 / 2 |
| Đã sinh / PASS / loại | 24 / 15 / 9 |
| Tỷ lệ PASS trong tập lưu | 62,5% |
| Trùng bị bỏ / cặp ưu tiên | 0 / 9 |
| Task có cả PASS và FAIL | 9/12 |
| Tham chiếu PASS / ca thử lách bị chặn | 12/12 / 18/18 |

Cả 9 mẫu loại là `NON_OPTIMAL`: giao được hàng nhưng chưa rẻ nhất. Ví dụ `sample-001-a` tốn **12** so với tối ưu **10**; `sample-003-a`: **11** so với **9**. [summary.json](data/summary.json) lưu số đếm; [rejected.jsonl](data/rejected.jsonl) giữ toàn bộ mẫu loại và trace.

## Dataset

[24 phương án gốc](data/model_candidates.jsonl) gồm hai phương án mỗi bản đồ, được giữ nguyên khi chấm. [provenance.json](data/provenance.json) lưu cấu hình thí nghiệm. Dijkstra xác nhận task giải được và chấm; lời giải tham chiếu được lưu riêng, không cộng vào số phương án.

[accepted.jsonl](data/accepted.jsonl) giữ 15 mẫu kèm prompt/trace; [preferences.jsonl](data/preferences.jsonl) có 9 cặp tốt/xấu cùng task. Chia theo **task**: train 8 task/9 mẫu giữ, validation 2/3, test 2/3. Không đưa phương án cùng bản đồ sang nhiều split.

## Thử lừa và giới hạn

Verifier minh họa ngây thơ tin `final_position/has_parcel` bị lừa bởi trạng thái tự khai dù action đi ra biên. Verifier chính trả `SCHEMA_ERROR` với trường thừa và tự replay. Đây là demo điểm yếu, không phải lịch sử lỗi production. [18 ca thử](data/redteam.json) gồm giả state, khóa trùng, tự khai PASS, bỏ lấy hàng, xuyên tường, lệnh sau đích và quá giới hạn: tất cả bị chặn; mẫu hợp lệ đối chứng vẫn PASS.

Tập nhỏ, bản đồ tổng hợp: 62,5% chỉ mô tả tập đã lưu, không là benchmark độc lập. Chưa fine-tune hoặc đo cải thiện sau train. Quy trình tạo task và chấm lại tái lập được; lệnh chạy chỉ chấm các phương án có sẵn.

[Báo cáo chi tiết](docs/EXPERIMENT.md) · [TEAM.md](TEAM.md) · [Đề gốc](docs/LAB_BRIEF.md) · [Rubric](RUBRIC.md) · [Guide gốc](guide/index.html).
