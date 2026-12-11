# Import thư viện JSON để đọc Knowledge Base.
import json

# Import Path để xử lý đường dẫn file.
from pathlib import Path

# Khai báo thư mục chứa dữ liệu DXA DANA.
DANA = Path(r"D:\dev-projects\dev-projects\dxa-automative-agent_dana\data")

# Khai báo bốn nguồn Knowledge Base cần kiểm tra.
SOURCES = {
    "knowledge.json": 26,
    "knowledge_batch2.json": 27,
    "knowledge_expert.json": 2,
    "knowledge_youtube_update.json": 70,
}

# Khởi tạo danh sách lưu toàn bộ knowledge cases.
all_cases = []

# Đọc lần lượt từng file Knowledge Base.
for filename, expected_count in SOURCES.items():

    # Tạo đường dẫn đầy đủ đến file JSON.
    file_path = DANA / filename

    # Dừng chương trình nếu không tìm thấy file nguồn.
    if not file_path.is_file():
        raise FileNotFoundError(f"Missing source: {file_path}")

    # Đọc nội dung JSON bằng UTF-8.
    data = json.loads(file_path.read_text(encoding="utf-8-sig"))

    # Lấy danh sách cases từ JSON.
    source_cases = data.get("cases", [])

    # Kiểm tra cấu trúc dữ liệu.
    if not isinstance(source_cases, list):
        raise ValueError(f"Invalid cases structure: {filename}")

    # Kiểm tra số lượng case của từng nguồn.
    if len(source_cases) != expected_count:
        raise ValueError(
            f"{filename}: expected {expected_count}, got {len(source_cases)}"
        )

    # Giữ nguyên dữ liệu và bổ sung tên file nguồn.
    for case in source_cases:
        all_cases.append({
            **case,
            "_source": filename
        })

    # In kết quả kiểm tra từng file.
    print(f"[PASS] {filename}: {len(source_cases)} cases")

# Kiểm tra tổng số case của cả bốn nguồn.
if len(all_cases) != 125:
    raise ValueError(f"Expected 125 cases, got {len(all_cases)}")

# In tổng kết khi toàn bộ kiểm tra thành công.
print("\n===== DXA-FT KNOWLEDGE LOADING =====")
print(f"Total cases: {len(all_cases)}")
print("Source files: 4")
print("DATA LOADING: PASS")
