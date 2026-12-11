import json
import time
import torch
from pathlib import Path
from transformers import (
    AutoTokenizer,
    AutoModelForCausalLM,
    BitsAndBytesConfig
)

# Khai báo đường dẫn.
ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "models/Qwen2.5-3B-Instruct"
TEST = ROOT / "data/splits/stage_7_4_2/test.jsonl"
OUTPUT = ROOT / "data/evaluation/baseline"

# Tạo thư mục kết quả.
OUTPUT.mkdir(parents=True, exist_ok=True)

print("===== DXA-FT STAGE 7.5 =====")

# Kiểm tra GPU.
assert torch.cuda.is_available()

# Cấu hình NF4 4-bit.
quantization = BitsAndBytesConfig(
    load_in_4bit=True,
    bnb_4bit_quant_type="nf4",
    bnb_4bit_compute_dtype=torch.bfloat16,
    bnb_4bit_use_double_quant=True
)

# Load tokenizer từ ổ cứng.
tokenizer = AutoTokenizer.from_pretrained(
    MODEL,
    local_files_only=True
)

print("Loading base model into GPU...")

# Load model vào GPU.
model = AutoModelForCausalLM.from_pretrained(
    MODEL,
    quantization_config=quantization,
    device_map={"": 0},
    torch_dtype=torch.bfloat16,
    local_files_only=True,
    trust_remote_code=False
)

# Chuyển sang chế độ inference.
model.eval()

print("MODEL LOAD: PASS")

# Đọc 6 mẫu Test Dataset.
records = [
    json.loads(line)
    for line in TEST.read_text(
        encoding="utf-8-sig"
    ).splitlines()
    if line.strip()
]

assert len(records) == 6

results = []

# Reset thống kê GPU.
torch.cuda.reset_peak_memory_stats()

# Chạy lần lượt từng câu hỏi.
for index, record in enumerate(records, 1):

    # Chỉ đưa System và User vào model.
    # Không đưa đáp án Ground Truth vào prompt.
    messages = [
        message
        for message in record["messages"]
        if message["role"] != "assistant"
    ]

    # Tạo prompt đúng định dạng Qwen.
    prompt = tokenizer.apply_chat_template(
        messages,
        tokenize=False,
        add_generation_prompt=True
    )

    # Chuyển prompt thành tensor.
    inputs = tokenizer(
        prompt,
        return_tensors="pt",
        add_special_tokens=False
    ).to("cuda")

    # Đo thời gian inference.
    torch.cuda.synchronize()
    start = time.perf_counter()

    # Sinh câu trả lời, không cập nhật trọng số.
    with torch.inference_mode():
        output = model.generate(
            **inputs,
            max_new_tokens=512,
            do_sample=False,
            pad_token_id=tokenizer.eos_token_id
        )

    torch.cuda.synchronize()
    elapsed = time.perf_counter() - start

    # Chỉ lấy token do model sinh ra.
    generated = output[0][
        inputs["input_ids"].shape[1]:
    ]

    prediction = tokenizer.decode(
        generated,
        skip_special_tokens=True
    ).strip()

    # Lưu câu hỏi, đáp án chuẩn và đáp án AI.
    result = {
        "case_id": record["case_id"],
        "category": record["category"],
        "question": record["question"],
        "ground_truth": record["answer"],
        "baseline_answer": prediction,
        "latency_seconds": round(elapsed, 2),
        "generated_tokens": len(generated)
    }

    results.append(result)

    # Hiển thị kết quả từng câu.
    print(f"\n===== CASE {index}/6 =====")
    print("Case ID:", result["case_id"])
    print("Question:", result["question"])
    print("Ground Truth:", result["ground_truth"])
    print("Baseline Answer:", prediction)
    print("Latency:", result["latency_seconds"])

    # Lưu tiến độ sau mỗi câu.
    (OUTPUT / "baseline_results.json").write_text(
        json.dumps(
            results,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

# Báo cáo cuối cùng.
print("\n===== FINAL STATUS =====")
print("Evaluated samples:", len(results))
print("Peak allocated VRAM GiB:", round(
    torch.cuda.max_memory_allocated() / 1024**3, 2
))
print("Average latency:", round(
    sum(r["latency_seconds"] for r in results)
    / len(results), 2
))
print("Results:", OUTPUT / "baseline_results.json")
print("Accuracy scored: NO")
print("Training performed: NO")
print("STAGE 7.5 BASELINE GENERATION: PASS")
