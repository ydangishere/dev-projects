import json
from pathlib import Path
from transformers import AutoTokenizer

# Xác định thư mục dự án.
ROOT = Path(__file__).resolve().parents[1]

# Xác định model và dataset nguồn.
MODEL = ROOT / "models/Qwen2.5-3B-Instruct"
SOURCE = ROOT / "data/splits/stage_6_3"
OUTPUT = ROOT / "data/splits/stage_7_4_2"

# Tạo thư mục dataset mới.
OUTPUT.mkdir(parents=True, exist_ok=True)

# Load tokenizer local, không tải Internet.
tokenizer = AutoTokenizer.from_pretrained(
    MODEL,
    local_files_only=True,
    trust_remote_code=False
)

# Định nghĩa vai trò của DXA-FT.
SYSTEM = (
    "Bạn là trợ lý kỹ thuật chuyên chẩn đoán "
    "và sửa chữa xe máy. Trả lời chính xác, "
    "không suy đoán khi thiếu thông tin."
)

# Khai báo số mẫu cần giữ nguyên.
splits = {
    "train": 100,
    "validation": 6,
    "test": 6
}

print("===== DXA-FT STAGE 7.4.2 =====")

# Lưu tổng số mẫu.
total = 0

# Xử lý từng dataset.
for split, expected in splits.items():

    source_file = SOURCE / f"{split}.jsonl"
    output_file = OUTPUT / f"{split}.jsonl"

    # Đọc dữ liệu nguồn.
    records = [
        json.loads(line)
        for line in source_file.read_text(
            encoding="utf-8-sig"
        ).splitlines()
        if line.strip()
    ]

    # Kiểm tra số mẫu.
    assert len(records) == expected, split

    converted = []
    token_lengths = []

    # Chuyển đổi từng cặp QA.
    for record in records:

        question = record["question"]
        answer = record["answer"]

        # Không chấp nhận dữ liệu rỗng.
        assert question.strip()
        assert answer.strip()

        # Tạo hội thoại theo cấu trúc SFT.
        messages = [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": question},
            {"role": "assistant", "content": answer}
        ]

        # Áp dụng Chat Template của Qwen.
        text = tokenizer.apply_chat_template(
            messages,
            tokenize=False,
            add_generation_prompt=False
        )

        # Đếm số token, không thêm token đặc biệt lần hai.
        tokens = tokenizer(
            text,
            add_special_tokens=False
        )["input_ids"]

        token_lengths.append(len(tokens))

        # Giữ nguyên metadata và QA gốc.
        converted.append({
            **record,
            "messages": messages,
            "text": text,
            "token_count": len(tokens)
        })

    # Lưu dataset mới, không ghi đè dataset nguồn.
    with output_file.open("w", encoding="utf-8") as f:
        for record in converted:
            f.write(
                json.dumps(record, ensure_ascii=False)
                + "\n"
            )

    total += len(converted)

    # Báo cáo kết quả.
    print(f"\n===== {split.upper()} =====")
    print("Samples:", len(converted))
    print("Min tokens:", min(token_lengths))
    print("Max tokens:", max(token_lengths))
    print("Average tokens:", round(
        sum(token_lengths) / len(token_lengths), 2
    ))
    print("Samples over 512:", sum(
        n > 512 for n in token_lengths
    ))
    print("Samples over 1024:", sum(
        n > 1024 for n in token_lengths
    ))
    print("Status: PASS")

# Kiểm tra tổng số mẫu.
assert total == 112

print("\n===== FINAL STATUS =====")
print("Total samples:", total)
print("Original dataset preserved: YES")
print("Chat template applied: YES")
print("Training performed: NO")
print("STAGE 7.4.2: PASS")
