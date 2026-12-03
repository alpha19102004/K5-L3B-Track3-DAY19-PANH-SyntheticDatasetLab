# Team · LAB 19

## Thông tin nhóm

- Tên nhóm (`TenNhom`): **PANH**
- Lớp: **L3B**
- Số thành viên: **1**
- Nơi nộp: repository `K5-L3B-Track3-DAY19-PANH-SyntheticDatasetLab` hiện tại.
- Task: tìm đường giao hàng có gói hàng, tường và địa hình có trọng số; máy kiểm đúng luật và chi phí tối ưu.

## Thành viên

| STT | Họ và tên | MSSV | Vai |
| --: | --- | --- | --- |
| 1 | Phan Anh | 2A202604004 | Environment, verifier, thử lách, dataset, kiểm thử và README |

## PhanAnh-2A202604004

### Phần việc phụ trách

Toàn bộ hai phần của lab:

- Environment/task: `delivery_lab/environment.py`, `delivery_lab/tasks.py`.
- Verifier/thử lách: `delivery_lab/verifier.py`, `delivery_lab/redteam.py`.
- Phương án, chấm, lọc và xuất: `data/model_candidates.jsonl`, `delivery_lab/pipeline.py`, `lab.py`.
- Kiểm thử/tài liệu: `tests/test_lab.py`, `README.md`, `docs/EXPERIMENT.md`.

### Đóng góp cụ thể

Bài nộp có `reset/step`, kiểm JSON nghiêm ngặt, replay đường đi, lấy hàng trước đích và so với Dijkstra. Ca thử lách chính là khai giả vị trí đích/trạng thái có hàng: verifier minh họa tin trạng thái bị lừa, verifier chính từ chối trường thừa và tự tính trạng thái. Có 18 ca đối kháng và mẫu hợp lệ đối chứng.

Thí nghiệm có **24 phương án trên 12 task**; chấm giữ **15**, loại **9** do `NON_OPTIMAL`. Các phương án gốc được giữ nguyên, kể cả mẫu bị loại. Dữ liệu thử lách và lời giải tham chiếu lưu riêng, không cộng vào 24 phương án. Cấu hình và số liệu nằm trong `data/provenance.json` và `data/summary.json`.

### Bằng chứng có thể chạy lại

```powershell
python lab.py prepare
python lab.py run
python lab.py audit
python -m unittest discover -s tests -v
```

Kết quả: 12 task, 24 phương án, 15 giữ, 9 loại, 0 trùng; 9 cặp ưu tiên; 18/18 ca thử lách bị chặn. `data/summary.json` lưu số đếm, `data/graded.jsonl` lưu từng kết quả/trace, `data/manifest.json` lưu SHA-256. Bộ 11 test kiểm luật, chi phí, đối chiếu oracle bằng thuật toán độc lập trên 60 bản đồ, tách task và phát hiện sửa dữ liệu.

### Phần chưa thực hiện

Chưa fine-tune, chưa sinh bằng model local/API, chưa đo khái quát trên một lần sinh độc lập. Chỉ quy trình tạo task và chấm/lọc phản hồi lưu sẵn tái lập chính xác. Các giới hạn cũng được nêu trong README; không tuyên bố kết quả huấn luyện.
