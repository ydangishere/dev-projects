import json
from pathlib import Path
from huggingface_hub import snapshot_download
from transformers import AutoConfig, AutoTokenizer

# Xác định thư mục dự án.
ROOT = Path(__file__).resolve().parents[1]

# Khai báo model và thư mục lưu.
MODEL_ID = "Qwen/Qwen2.5-3B-Instruct"
MODEL_DIR = ROOT / "models/Qwen2.5-3B-Instruct"

# Tạo thư mục lưu model.
MODEL_DIR.mkdir(parents=True, exist_ok=True)

print("===== DXA-FT STAGE 7.4.1 =====")
print("Model:", MODEL_ID)
print("Destination:", MODEL_DIR)

# Tải trọng số, cấu hình và tokenizer.
snapshot_download(
    repo_id=MODEL_ID,
    local_dir=str(MODEL_DIR),
    allow_patterns=[
        "*.safetensors",
        "*.json",
        "*.txt",
        "*.model",
        "*.jinja",
        "*.md"
    ]
)

# Kiểm tra cấu hình model.
config = AutoConfig.from_pretrained(
    MODEL_DIR,
    local_files_only=True,
    trust_remote_code=False
)

# Kiểm tra tokenizer.
tokenizer = AutoTokenizer.from_pretrained(
    MODEL_DIR,
    local_files_only=True,
    trust_remote_code=False
)

# Kiểm tra các file trọng số.
weights = list(MODEL_DIR.glob("*.safetensors"))

if not weights:
    raise RuntimeError("Model weights missing")

# Kiểm tra các shard theo index nếu có.
index_path = MODEL_DIR / "model.safetensors.index.json"

if index_path.exists():
    index = json.loads(index_path.read_text(encoding="utf-8"))
    required = set(index["weight_map"].values())

    for filename in required:
        if not (MODEL_DIR / filename).is_file():
            raise RuntimeError("Missing shard: " + filename)

# Kiểm tra Chat Template.
if not tokenizer.chat_template:
    raise RuntimeError("Chat template missing")

# Thử định dạng một câu hỏi tiếng Việt.
messages = [
    {
        "role": "user",
        "content": "Xe máy khó khởi động thì cần kiểm tra gì?"
    }
]

formatted = tokenizer.apply_chat_template(
    messages,
    tokenize=False,
    add_generation_prompt=True
)

# Tính tổng dung lượng trọng số.
size_gb = sum(
    p.stat().st_size for p in weights
) / 1024**3

# Hiển thị kết quả.
print("\n===== MODEL VERIFICATION =====")
print("Model type:", config.model_type)
print("Weight files:", len(weights))
print("Weight size GiB:", round(size_gb, 2))
print("Tokenizer: PASS")
print("Chat template: PASS")
print("\nTemplate example:")
print(formatted)

print("\nBase model downloaded: YES")
print("Model loaded into GPU: NO")
print("Training performed: NO")
print("STAGE 7.4.1 DOWNLOAD: PASS")
