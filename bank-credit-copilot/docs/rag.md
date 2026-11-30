# Bước 7 — Qdrant và Hybrid Search

Khi cấu hình `QDRANT_URL`, truy xuất chính sách dùng hai nhánh trong Qdrant:

1. **Dense:** embedding 384 chiều từ `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`,
   chạy FastEmbed/ONNX trên CPU local.
2. **Sparse:** BM25 từ các từ tiếng Việt đã chuẩn hóa, giữ cụm `tối thiểu`/`tối đa` để
   không nhầm điều kiện tối thiểu với hạn mức tối đa. Trọng số BM25 được tính khi lập chỉ mục.

Qdrant thực hiện hai prefetch và gộp bằng weighted RRF (`k=2`, trọng số BM25 2, dense 1).
Ứng dụng xếp lại tối đa 20 ứng viên bằng độ bao phủ từ khóa có trọng số IDF, rồi lấy
3 điều khoản. Nếu điều khoản đầu tiên có độ bao phủ dưới 0,5, câu hỏi bị từ chối.
Điểm fusion/rerank dùng để xếp thứ tự, không phải xác suất câu trả lời đúng.

```mermaid
flowchart LR
    P["Chính sách Markdown đã review"] --> I["Collection theo hash chính sách/model/tokenizer"]
    Q["Câu hỏi"] --> D["Embedding đa ngôn ngữ local"]
    Q --> B["BM25 query"]
    I --> V[("Qdrant: dense + sparse")]
    D --> V
    B --> V
    V --> F["Weighted RRF + độ bao phủ từ khóa"]
    F --> G{"Đủ liên quan?"}
    G -- Có --> A["Trả lời với trích dẫn điều khoản"]
    G -- Không --> R["Từ chối: không có quy định phù hợp"]
```

## Chạy local

```powershell
uv pip install --python .venv/Scripts/python.exe -r requirements-dev.txt
docker compose up -d --wait postgres qdrant
$env:DATABASE_URL = 'postgresql://copilot:copilot-demo@localhost:5433/credit_copilot'
$env:QDRANT_URL = 'http://127.0.0.1:6333'
.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Dừng phiên Copilot cũ trước khi mở lại trên cổng 8000. Có thể đặt hai URL trong `.env`
để các lần khởi động sau tự nạp. Docker Compose toàn stack đã truyền URL Qdrant nội bộ
cho Copilot. Qdrant server được cố định ở **v1.20.2**, client **1.20.0**, FastEmbed **0.9.1**.

Lần đầu tải model khoảng 220 MB từ Hugging Face; các lần sau dùng cache
`data/embeddings` (Docker dùng volume `/app/data/embeddings`). Câu hỏi và chính sách
được embedding local, không gọi dịch vụ inference cloud. Model MiniLM có giới hạn đầu
vào 128 token; nhánh BM25 vẫn lập chỉ mục toàn bộ điều khoản. Không dùng hashing vector
giả lập cho nhánh dense Qdrant; nhánh pgvector cũ vẫn dùng hashing khi chọn chế độ cũ.

- Copilot: http://localhost:8000
- Trạng thái: http://localhost:8000/health → `storage.policy.backend=qdrant-hybrid`
- Qdrant dashboard: http://localhost:6333/dashboard
- API Q&A: `POST /api/policy/ask`; response có `retrieval_backend`, `sources`, `cited`.

Nếu chưa bật LLM, câu trả lời trích trực tiếp điều khoản. Nếu bật LLM, pipeline hiện có
vẫn kiểm tra trích dẫn và con số sau khi sinh câu trả lời. Bước này kiểm chứng truy xuất;
chưa đo lại chất lượng sinh văn bản với model LLM thật.

## Phiên bản, lỗi và fallback

Collection được đặt theo hash của phiên bản/chính sách, model và bộ token. Mỗi điều khoản
có ID xác định; khởi động lại không nhân đôi 19 điểm. Nếu chính sách thay đổi dù giữ nguyên
nhãn phiên bản, collection mới được tạo. Không xóa collection cũ tự động để tránh ảnh hưởng
phiên ứng dụng còn đang đọc. Vận hành production cần bổ sung chính sách lưu/xóa phiên bản cũ.

Mỗi truy vấn lọc đúng version/hash. Payload nhận về phải khớp nội dung chính sách local;
nếu không khớp, ứng dụng loại kết quả và chuyển về BM25. PostgreSQL tiếp tục lưu chính sách
và audit; Qdrant không chứa hồ sơ khách hàng, PDF hay dữ liệu tài khoản.

Khi Qdrant/model lỗi lúc khởi tạo hoặc truy vấn, backend chuyển sang `bm25-memory`;
`/health` công bố loại lỗi và API công bố backend đang dùng. Khởi động lại Copilot sau
khi sửa lỗi để kết nối lại Qdrant. Khi không cấu hình Qdrant, chế độ pgvector/BM25 cũ vẫn
hoạt động. Một lỗi Qdrant không làm thay đổi Rule Engine hay quyết định tín dụng.

## Kiểm chứng

```powershell
$env:TEST_DATABASE_URL = 'postgresql://copilot:copilot-demo@localhost:5433/credit_copilot'
$env:TEST_QDRANT_URL = 'http://127.0.0.1:6333'
.venv\Scripts\python -m pytest -q
.venv\Scripts\python scripts/evaluate_rag.py
.venv\Scripts\python -m ruff check .
```

Evaluation dùng 16 câu gốc và 18 câu bổ sung trong `eval/rag_questions.json`, chạy riêng
BM25 và Qdrant Hybrid, lưu `data/rag-evaluation.json`. Tất cả câu phải đạt thì script trả
exit code 0. Câu hỏi thiếu giấy tờ chấp nhận cả Điều 2 và Điều 6.2 vì hai điều khoản đều
nêu rõ kết luận cần bổ sung hồ sơ. Đây là bộ regression nhỏ, không đại diện độ chính xác
trên mọi câu hỏi thực tế.

Integration tests dùng Qdrant thật và embedding thật; kiểm tra dense/sparse, nội dung
trả lời, tái sử dụng index, chính sách mới và payload sai. Các collection test có prefix
ngẫu nhiên riêng và chỉ các collection đó được dọn sau khi test.

Nguồn kỹ thuật: [Qdrant Hybrid Queries](https://qdrant.tech/documentation/hybrid-queries/),
[FastEmbed models](https://qdrant.tech/documentation/embeddings/fastembed/).
