# Bước 8 — Kiểm thử bản đóng gói và triển khai local

`docker-compose.verify.yml` tạo một môi trường kiểm thử tách khỏi phiên Python local:
Copilot, PostgreSQL/pgvector, Qdrant, Prometheus và Grafana. Môi trường này dùng dữ liệu
mẫu và chế độ không gọi LLM; dense embeddings vẫn chạy thật trên CPU.

## Build và khởi động

```powershell
docker build -t bank-credit-copilot:verified .
docker compose -p credit-copilot-verify -f docker-compose.yml -f docker-compose.verify.yml up -d --no-build --wait --wait-timeout 600 copilot prometheus grafana
.venv\Scripts\python scripts/deployment_smoke.py
```

| Thành phần | Địa chỉ local |
| --- | --- |
| Copilot bản Docker | http://localhost:8002 |
| PostgreSQL | localhost:5435 |
| Qdrant | http://localhost:6335/dashboard |
| Prometheus | http://localhost:9092 |
| Grafana | http://localhost:3002 |

Profile này chỉ bind cổng vào loopback. Các volume mang prefix `credit-copilot-verify`,
độc lập với PostgreSQL/Airflow của phiên phát triển. Copilot chạy bằng user UID 10001.
Lần chạy đầu cần tải và cache model embedding vào volume dữ liệu của Copilot.

## Kiểm tra được thực hiện

`scripts/deployment_smoke.py` kiểm tra bằng HTTP trên container đang chạy:

- Kết nối PostgreSQL thật, Qdrant Hybrid, audit JSONB và trang giao diện.
- Sáu hồ sơ mẫu có kết luận đúng, upload hồ sơ PDF hoạt động.
- 34 câu hỏi chính sách có trích dẫn hoặc từ chối đúng.
- Request không hợp lệ trả 422/404; audit không chứa số CCCD mẫu nguyên vẹn.
- Endpoint Prometheus hoạt động.
- 20 câu hỏi với concurrency 4; lưu độ trễ p50/p95 để tham khảo.

Báo cáo lưu tại `data/deployment-verification.json`. Đây là smoke/load test nhỏ trên máy
local, không phải chứng nhận năng lực tải hoặc độ an toàn production.

Kiểm thử hồi quy đầy đủ (bao gồm PostgreSQL/Qdrant thật trên cổng phát triển):

```powershell
$env:TEST_DATABASE_URL = 'postgresql://copilot:copilot-demo@localhost:5433/credit_copilot'
$env:TEST_QDRANT_URL = 'http://127.0.0.1:6333'
.venv\Scripts\python -m pytest -q
.venv\Scripts\python -m ruff check .
.venv\Scripts\python scripts/evaluate_rag.py
```

Các test Docker/HTTP độc lập với các test Airflow/GX; xem [Airflow](airflow.md) và
[Data Quality](data-quality.md) để chạy lại scheduler và quality gate.

## Khởi động lại và dừng

```powershell
docker compose -p credit-copilot-verify -f docker-compose.yml -f docker-compose.verify.yml restart copilot
docker compose -p credit-copilot-verify -f docker-compose.yml -f docker-compose.verify.yml stop
```

Các lệnh này giữ volume chứa chính sách, audit và vector. Chỉ dùng đúng project name
`credit-copilot-verify` để tránh tác động tới phiên phát triển.

## Phần còn lại khi đưa lên production thật

Chưa có thông tin VPS/cloud đích nên chưa triển khai Internet hay môi trường ngân hàng.
Trước triển khai thật cần chọn host/domain, cấu hình TLS và xác thực/phân quyền API,
thay thông tin đăng nhập demo, quản lý secrets, thiết lập backup/restore và kiểm thử tải
theo lưu lượng thực tế. API hiện vẫn là demo không xác thực; profile verify chỉ dành cho
loopback. Kiểm thử LLM thật, Llama Guard, Langfuse và chất lượng sinh văn bản phải chạy
với model/endpoint của môi trường đích. Không thể đánh dấu toàn bộ bước production hoàn tất
chỉ từ kết quả local này.
