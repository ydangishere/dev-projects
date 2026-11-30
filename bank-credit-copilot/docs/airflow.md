# Bước 5 — Pipeline dữ liệu với Airflow

Pipeline `credit_loan_ingestion` đọc hồ sơ PDF/TXT và cập nhật PostgreSQL lúc **02:00
mỗi ngày, múi giờ Asia/Ho_Chi_Minh**. Nguồn mặc định là 6 hồ sơ giả lập trong `samples/`
(24 tài liệu). Chưa kết nối LOS hay core banking thật.

```mermaid
flowchart LR
    S["cases.json + PDF/TXT"] --> I["ingest_documents<br/>kiểm tra đầu vào · trích số liệu · SHA-256"]
    I --> DB[("PostgreSQL<br/>ingested_cases · ingested_documents · ingestion_runs")]
    DB --> V["verify_batch<br/>đối chiếu kết quả đã commit"]
```

## Khởi động trên Windows / Docker Desktop

Từ thư mục `bank-credit-copilot`:

```powershell
docker compose --profile airflow up -d --build --wait airflow
```

Mở **http://localhost:8081**, đăng nhập bằng tài khoản `admin`. Đọc mật khẩu tự sinh:

```powershell
docker compose exec -T airflow cat /opt/airflow/simple_auth_manager_passwords.json.generated
```

DAG tự bật khi được tạo. `catchup=False` bỏ qua các kỳ lịch sử; scheduler vẫn có thể
chạy kỳ gần nhất ngay sau lần khởi động đầu tiên. Chỉ một DAG run hoạt động tại một
thời điểm. Mỗi task retry tối đa 2 lần, cách nhau 1 phút; toàn bộ DAG timeout sau 30 phút.
Lịch chỉ chạy khi Docker Desktop và container Airflow đang hoạt động.

Để chạy ngay và kiểm tra cả hai task qua scheduler thật:

```powershell
.venv\Scripts\python scripts/airflow_smoke.py
```

Kết quả được lưu ở `data/airflow-verification.json` (không đưa vào Git).

Để dừng riêng Airflow mà giữ dữ liệu và Copilot:

```powershell
docker compose --profile airflow stop airflow airflow-db
```

## Dữ liệu đầu vào và dữ liệu được lưu

Mỗi nguồn có `cases.json`:

```json
[
  {"case_id": "HS-001", "folder": "hs-001"},
  {"case_id": "HS-002", "folder": "hs-002"}
]
```

Mỗi folder chứa 1–8 PDF/TXT, tối đa 10 MB/tệp. Tên folder và case ID chỉ gồm chữ ASCII,
số, dấu gạch ngang hoặc gạch dưới; không dùng tên người/CCCD làm mã hồ sơ hay tên file.
Manifest không được rỗng, không được trùng ID/folder hay dẫn ra ngoài thư mục nguồn.
PDF hỏng hoặc scan không có chữ làm batch thất bại. OCR chưa được triển khai.
[Great Expectations ở bước 6](data-quality.md) kiểm tra batch trước khi publish:
lỗi dữ liệu chặn ghi DB, thiếu trường tạo cảnh báo để xử lý tiếp.

| Bảng | Nội dung |
| --- | --- |
| `ingested_cases` | Mã hồ sơ, folder, hash, số tài liệu, số tiền vay, kỳ hạn, nghĩa vụ nợ, lương hợp đồng và dòng lương đọc được bằng regex |
| `ingested_documents` | Tên file, hash SHA-256, loại tài liệu, số trang, dung lượng |
| `ingestion_runs` | Run ID, số lần thử, thời gian, trạng thái, số hồ sơ đổi/không đổi, loại lỗi |

Không lưu PDF, toàn văn tài liệu, họ tên, CCCD hay số tài khoản vào các bảng ingestion.
Chỉ các trường số nằm trong allowlist được lưu; trường regex không đọc được để thiếu,
không tự đoán. Không gọi LLM và không quyết định duyệt vay. XCom chỉ chứa bốn bộ đếm.
Tên file và mã hồ sơ vẫn là metadata vận hành; dùng mã không định danh như ví dụ trên.

Hash tính trên nội dung đã đọc và phiên bản pipeline. Hồ sơ không đổi không bị ghi lại
phần dữ liệu; chỉ cập nhật lần nhìn thấy gần nhất. Chạy lại cùng run ID tăng `attempts`
và không tạo trùng hồ sơ/tài liệu. Các hồ sơ trong manifest được cập nhật trong **một
transaction**; lỗi giữa chừng rollback toàn bộ batch, rồi ghi trạng thái `failed` riêng.
Lỗi kết nối PostgreSQL làm task thất bại để Airflow retry, không báo thành công qua fallback.

Manifest có tính bổ sung: hồ sơ không còn trong manifest vẫn được giữ trong DB. Với hồ sơ
có trong manifest, danh sách file hiện tại thay thế danh sách cũ; file bị bỏ sẽ được bỏ
khỏi metadata của hồ sơ đó. Hãy hoàn tất việc ghi nguồn trước 02:00 và không sửa nguồn
trong khi pipeline đang đọc. Bước này chưa cung cấp snapshot giao dịch cho hệ thống nguồn.

Dữ liệu ingestion đã được bước 6 kiểm tra chất lượng trước khi ghi. API thẩm định hiện
tại vẫn đọc file khi được yêu cầu, chưa tự thẩm định tất cả hồ sơ do Airflow nhập.

## Cấu hình nguồn khác

Đặt trong `.env` rồi chạy lại lệnh Compose:

```dotenv
AIRFLOW_PORT=8081
INGESTION_SOURCE_PATH=./samples
INGESTION_SOURCE_NAME=sample-loans
```

Nguồn được mount read-only vào container. Đổi `INGESTION_SOURCE_NAME` khi chuyển sang
một bộ dữ liệu độc lập để không trộn các mã hồ sơ trùng nhau. Metadata của Airflow dùng
PostgreSQL và volume riêng; dữ liệu hồ sơ dùng PostgreSQL đã có từ bước 4.

Chạy cùng logic thủ công mà không cần cài Airflow trên Windows:

```powershell
$env:DATABASE_URL = 'postgresql://copilot:copilot-demo@localhost:5433/credit_copilot'
.venv\Scripts\python scripts/ingest_loans.py --source-dir samples --source-name sample-loans
```

Copilot cung cấp `GET /api/ingestion` để xem số hồ sơ/tài liệu và lần chạy gần nhất.
Sau khi cập nhật code, khởi động lại Copilot để nạp endpoint này.

## Kiểm thử

```powershell
$env:TEST_DATABASE_URL = 'postgresql://copilot:copilot-demo@localhost:5433/credit_copilot'
.venv\Scripts\python -m pytest -q
.venv\Scripts\python -m ruff check .
docker compose exec -T airflow airflow dags list-import-errors --output json
.venv\Scripts\python scripts/airflow_smoke.py
```

Integration tests tạo schema riêng ngẫu nhiên và chỉ dọn schema đó sau mỗi test.
Chúng kiểm tra retry/idempotency, file thay đổi, file bị bỏ, nguồn lỗi và rollback khi
PostgreSQL từ chối một bản ghi giữa batch. Không có `TEST_DATABASE_URL` thì các test
PostgreSQL được đánh dấu skip; các unit test vẫn chạy.

## Phạm vi triển khai

Đây là cấu hình local/demo dùng Airflow **3.3.1**, `standalone`, `LocalExecutor` và Simple
Auth Manager. Chưa phải triển khai production ở bước 8. Image Airflow tách dependency
khỏi FastAPI và không cần Ollama/LiteLLM để chạy ingestion.

Tham khảo chính thức: [Airflow standalone](https://airflow.apache.org/docs/apache-airflow/3.3.1/start.html)
và [Simple Auth Manager](https://airflow.apache.org/docs/apache-airflow/3.3.1/core-concepts/auth-manager/simple/index.html).
