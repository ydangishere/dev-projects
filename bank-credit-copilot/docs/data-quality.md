# Bước 6 — Great Expectations

Mỗi lần nhập hồ sơ, `run_ingestion()` chạy Great Expectations **1.25.0** trên chính
batch đã đọc vào bộ nhớ, trước transaction cập nhật hồ sơ. Không đọc lại nguồn giữa
kiểm tra và ghi DB, không có cờ bỏ qua bước kiểm tra. Cả CLI lẫn Airflow dùng cùng logic.

```mermaid
flowchart LR
    R["Đọc PDF/TXT · trích số liệu"] --> GX["Great Expectations<br/>5 suites · tối đa 28 checks"]
    GX --> REPORT[("data_quality_reports<br/>run ID · attempt · hash · kết quả")]
    REPORT --> G{"Có lỗi chặn?"}
    G -- Có --> FAIL["Task failed<br/>giữ nguyên dữ liệu cũ"]
    G -- Không --> DB["Commit hồ sơ vào PostgreSQL"]
    DB --> VERIFY["verify_batch<br/>đối chiếu run, attempt và hash"]
```

## Quy tắc

| Mức | Kiểm tra | Kết quả khi không đạt |
| --- | --- | --- |
| Lỗi | Batch không rỗng; mã hồ sơ không trùng, đúng định dạng; hash SHA-256 hợp lệ | Chặn cả batch |
| Lỗi | 1–8 tài liệu/hồ sơ; cặp mã hồ sơ/tên file không trùng; trang và dung lượng dương, tối đa 10 MB/file | Chặn cả batch |
| Lỗi | Trường số đã trích là số nguyên; số tiền vay, kỳ hạn và lương nếu có phải dương; nghĩa vụ nợ không âm | Chặn cả batch |
| Lỗi | Dòng lương có ngày hợp lệ và số tiền nguyên dương | Chặn cả batch |
| Cảnh báo | Thiếu số tiền vay, kỳ hạn hoặc lương hợp đồng | Lưu dữ liệu và cảnh báo |
| Cảnh báo | Thiếu một trong bốn loại giấy tờ hoặc chưa đủ ba tháng lương khác nhau | Lưu dữ liệu và cảnh báo |
| Cảnh báo | Không phân loại được tài liệu | Lưu dữ liệu và cảnh báo |

Có 5 suites, 28 checks khi batch có dòng lương. Nếu không có dòng lương thì bỏ suite
`salary_validity` (4 checks) và kiểm tra thiếu tháng lương bằng cảnh báo completeness.
`warning_count` là **số kiểm tra cảnh báo không đạt**, không phải số hồ sơ lỗi.

Đây là chất lượng dữ liệu, không phải kết quả duyệt vay. Ví dụ vay 900 triệu hoặc lương
5 triệu vẫn là dữ liệu hợp lệ; Rule Engine quyết định có đáp ứng chính sách tín dụng hay
không. Hồ sơ viết theo mẫu khác khiến regex trích thiếu được giữ để xử lý tiếp.
Kiểm tra áp dụng trên dữ liệu sau trích xuất, chưa xác minh sự thật của giấy tờ gốc hay
độ chính xác đầy đủ của regex/OCR. PDF hỏng hoặc không có chữ bị chặn ở bước đọc nguồn,
trước GX; lần đó không có báo cáo chất lượng mới.

## Báo cáo và hành vi lỗi

`data_quality_reports` giữ kết quả từng `(source_name, run_id, attempt)`, gồm thời điểm,
hash của batch, phiên bản GX/suite, số lượng dòng và trạng thái từng check. Báo cáo lưu
riêng trước khi publish nên vẫn xem được khi batch bị từ chối. Retry tạo báo cáo mới,
không ghi đè lịch sử. Báo cáo chỉ chứa metadata kiểm tra và bộ đếm, không lưu giá trị
không đạt, mẫu dòng, toàn văn hoặc số định danh khách hàng. GX chạy ephemeral, tắt analytics.

Lỗi chất lượng khiến Airflow đánh dấu failed ngay bằng `AirflowFailException`, tránh
retry dữ liệu không đổi. Lỗi hạ tầng hoặc validator vẫn dùng chính sách retry của DAG.
Nếu validator hoặc nơi lưu báo cáo lỗi, không publish dữ liệu. Nếu ghi hồ sơ lỗi sau khi
chất lượng đạt, báo cáo có thể `passed=true` nhưng `ingestion_status=failed`: hai kết quả
này phản ánh hai bước khác nhau.

Xem tại **http://localhost:8000/api/quality**, hoặc thêm `?run_id=...` để chọn lần chạy.
`latest_ingestion` chỉ rõ lần nhập gần nhất, `validation` chỉ rõ báo cáo gần nhất phù hợp.
Nếu nguồn lỗi trước GX, báo cáo cũ không được coi là kết quả của lần nhập mới.

## Chạy và xác minh

```powershell
uv pip install --python .venv/Scripts/python.exe -r requirements-dev.txt
docker compose --profile airflow up -d --build --wait airflow
.venv\Scripts\python scripts/airflow_smoke.py
```

Smoke test kích hoạt scheduler thật, xác minh hai task thành công và có báo cáo GX đạt.
Kết quả lưu trong `data/airflow-verification.json`. Khởi động lại Copilot để nạp endpoint
`/api/quality` nếu đang chạy phiên bản cũ.

Chỉ kiểm tra nguồn, không ghi hồ sơ vào DB:

```powershell
.venv\Scripts\python scripts/validate_data.py --source-dir samples
```

Báo cáo được ghi vào `data/quality-preview.json`; exit code 1 khi có lỗi chặn, 0 nếu chỉ
có cảnh báo hoặc tất cả đạt. Đổi `--output` để lưu bản riêng. Lỗi đọc nguồn/validator
kết thúc bằng lỗi và không tạo báo cáo mới; không dùng file preview cũ làm kết quả lần mới.

Kiểm thử bao gồm batch hợp lệ, số 0/âm, vô hạn, mã trùng, hash hỏng, ngày lương sai,
báo cáo không chứa dữ liệu dòng, cảnh báo không chặn, lỗi hạ tầng không publish và giữ
nguyên DB khi quality gate từ chối:

```powershell
$env:TEST_DATABASE_URL = 'postgresql://copilot:copilot-demo@localhost:5433/credit_copilot'
.venv\Scripts\python -m pytest -q
```

Tham khảo: [GX DataFrames](https://docs.greatexpectations.io/docs/core/connect_to_data/dataframes/)
và [GX Data Context](https://docs.greatexpectations.io/docs/core/set_up_a_gx_environment/create_a_data_context/).
