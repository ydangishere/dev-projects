import json
import time
import math
import re
import unicodedata
from collections import defaultdict
from pathlib import Path

import torch

from transformers import (
    AutoTokenizer,
    AutoModelForCausalLM,
    BitsAndBytesConfig
)

from peft import PeftModel

# Xac dinh duong dan.
ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "models/Qwen2.5-3B-Instruct"
ADAPTER = ROOT / "outputs/dxa-ft-v1/best_adapter"
DATA = ROOT / "data/splits/stage_7_4_2/train.jsonl"
OUTPUT = ROOT / "data/evaluation/knowledge_diagnostic"

OUTPUT.mkdir(parents=True, exist_ok=True)

print("===== STAGE 7.9.1 KNOWLEDGE DIAGNOSTIC =====")

# Load tokenizer.
tokenizer = AutoTokenizer.from_pretrained(
    ADAPTER,
    local_files_only=True
)

# Cau hinh quantization.
quant = BitsAndBytesConfig(
    load_in_4bit=True,
    bnb_4bit_quant_type="nf4",
    bnb_4bit_compute_dtype=torch.bfloat16,
    bnb_4bit_use_double_quant=True
)

# Load Base Model.
base = AutoModelForCausalLM.from_pretrained(
    MODEL,
    quantization_config=quant,
    device_map={"": 0},
    torch_dtype=torch.bfloat16,
    local_files_only=True,
    trust_remote_code=False
)

# Load LoRA Adapter.
model = PeftModel.from_pretrained(
    base,
    ADAPTER,
    is_trainable=False
)

model.eval()
model.config.use_cache = True

assert not any(
    p.requires_grad for p in model.parameters()
)

print("BASE MODEL: PASS")
print("LORA ADAPTER: PASS")

# Doc 100 mau Training Dataset.
records = [
    json.loads(line)
    for line in DATA.read_text(
        encoding="utf-8-sig"
    ).splitlines()
    if line.strip()
]

assert len(records) == 100

print("Training samples:", len(records))
print("Test dataset used: NO")

# Chuan hoa van ban de so sanh.
def normalize(text):
    text = unicodedata.normalize("NFC", text)
    return re.findall(r"\w+", text.lower())

# Tinh Token F1 theo muc do trung lap tu.
def token_f1(prediction, reference):

    from collections import Counter

    pred = normalize(prediction)
    ref = normalize(reference)

    if not pred or not ref:
        return 0.0

    common = sum(
        (Counter(pred) & Counter(ref)).values()
    )

    precision = common / len(pred)
    recall = common / len(ref)

    if precision + recall == 0:
        return 0.0

    return 2 * precision * recall / (
        precision + recall
    )

# Chuan bi prompt va Ground Truth.
def prepare(record):

    prompt = tokenizer.apply_chat_template(
        record["messages"][:-1],
        tokenize=False,
        add_generation_prompt=True
    )

    full = tokenizer.apply_chat_template(
        record["messages"],
        tokenize=False,
        add_generation_prompt=False
    )

    prefix = tokenizer(
        prompt,
        add_special_tokens=False
    )["input_ids"]

    ids = tokenizer(
        full,
        add_special_tokens=False
    )["input_ids"]

    assert ids[:len(prefix)] == prefix
    assert len(prefix) < len(ids) <= 512

    labels = (
        [-100] * len(prefix)
        + ids[len(prefix):]
    )

    inputs = tokenizer(
        prompt,
        return_tensors="pt",
        add_special_tokens=False
    ).to("cuda")

    x = torch.tensor([ids], device="cuda")
    y = torch.tensor([labels], device="cuda")

    loss_inputs = {
        "input_ids": x,
        "attention_mask": torch.ones_like(x),
        "labels": y
    }

    return inputs, loss_inputs

# Tinh Answer Loss va sinh cau tra loi.
def evaluate(inputs, loss_inputs):

    with torch.inference_mode():

        loss = model(
            **loss_inputs,
            use_cache=False
        ).loss.item()

        assert math.isfinite(loss)

        torch.cuda.synchronize()
        start = time.perf_counter()

        generated = model.generate(
            **inputs,
            max_new_tokens=512,
            do_sample=False,
            pad_token_id=tokenizer.eos_token_id
        )

        torch.cuda.synchronize()

        latency = time.perf_counter() - start

    new_tokens = generated[
        0, inputs["input_ids"].shape[1]:
    ]

    answer = tokenizer.decode(
        new_tokens,
        skip_special_tokens=True
    ).strip()

    return {
        "answer": answer,
        "loss": loss,
        "latency": latency,
        "generated_tokens": len(new_tokens)
    }

# Khoi tao ket qua.
results = []
categories = defaultdict(list)

torch.cuda.reset_peak_memory_stats()
start = time.perf_counter()

# Kiem tra 100 cau hoi.
for index, record in enumerate(records, 1):

    inputs, loss_inputs = prepare(record)

    # Tat Adapter de danh gia Base Model.
    with model.disable_adapter():
        baseline = evaluate(inputs, loss_inputs)

    # Bat Adapter de danh gia Fine-tuned Model.
    fine_tuned = evaluate(inputs, loss_inputs)

    reference = record["answer"]

    # Tinh muc do trung lap voi dap an.
    base_f1 = token_f1(
        baseline["answer"],
        reference
    )

    ft_f1 = token_f1(
        fine_tuned["answer"],
        reference
    )

    # Tinh muc giam Answer Loss.
    loss_reduction = (
        baseline["loss"] - fine_tuned["loss"]
    ) / max(baseline["loss"], 1e-12) * 100

    result = {
        "case_id": record["case_id"],
        "category": record["category"],
        "question": record["question"],
        "ground_truth": reference,
        "base_answer": baseline["answer"],
        "fine_tuned_answer": fine_tuned["answer"],
        "base_loss": baseline["loss"],
        "fine_tuned_loss": fine_tuned["loss"],
        "loss_reduction_percent": loss_reduction,
        "base_token_f1": base_f1,
        "fine_tuned_token_f1": ft_f1,
        "base_latency": baseline["latency"],
        "fine_tuned_latency": fine_tuned["latency"],
        "base_generated_tokens":
            baseline["generated_tokens"],
        "fine_tuned_generated_tokens":
            fine_tuned["generated_tokens"]
    }

    results.append(result)
    categories[record["category"]].append(result)

    # Luu ket qua sau moi cau hoi.
    (OUTPUT / "diagnostic_results.json").write_text(
        json.dumps(
            results,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    # In tien do.
    print(
        f"[{index}/100] "
        f"{record['case_id']} | "
        f"Base Loss: {baseline['loss']:.4f} | "
        f"FT Loss: {fine_tuned['loss']:.4f} | "
        f"Reduction: {loss_reduction:.2f}% | "
        f"F1: {base_f1:.3f} -> {ft_f1:.3f}",
        flush=True
    )

# Ham tinh gia tri trung binh.
def average(items, key):
    return sum(r[key] for r in items) / len(items)

# Tong hop theo nhom kien thuc.
category_report = []

for category, items in sorted(categories.items()):

    category_report.append({
        "category": category,
        "samples": len(items),
        "base_loss": average(items, "base_loss"),
        "fine_tuned_loss":
            average(items, "fine_tuned_loss"),
        "base_token_f1":
            average(items, "base_token_f1"),
        "fine_tuned_token_f1":
            average(items, "fine_tuned_token_f1"),
        "loss_improved_cases": sum(
            r["fine_tuned_loss"] < r["base_loss"]
            for r in items
        )
    })

# Sap xep cac case co FT Loss cao nhat.
worst_cases = sorted(
    results,
    key=lambda r: r["fine_tuned_loss"],
    reverse=True
)[:20]

# Xuat 20 case can review uu tien.
(OUTPUT / "worst_cases.json").write_text(
    json.dumps(
        worst_cases,
        ensure_ascii=False,
        indent=2
    ),
    encoding="utf-8"
)

# Xuat bao cao theo category.
(OUTPUT / "category_report.json").write_text(
    json.dumps(
        category_report,
        ensure_ascii=False,
        indent=2
    ),
    encoding="utf-8"
)

# Xuat bao cao tong hop.
summary = {
    "training_samples": len(results),
    "knowledge_categories": len(categories),
    "average_base_loss":
        average(results, "base_loss"),
    "average_fine_tuned_loss":
        average(results, "fine_tuned_loss"),
    "average_base_token_f1":
        average(results, "base_token_f1"),
    "average_fine_tuned_token_f1":
        average(results, "fine_tuned_token_f1"),
    "loss_improved_cases": sum(
        r["fine_tuned_loss"] < r["base_loss"]
        for r in results
    ),
    "token_f1_improved_cases": sum(
        r["fine_tuned_token_f1"] > r["base_token_f1"]
        for r in results
    ),
    "empty_base_answers": sum(
        not r["base_answer"] for r in results
    ),
    "empty_fine_tuned_answers": sum(
        not r["fine_tuned_answer"] for r in results
    ),
    "peak_allocated_vram_gib":
        torch.cuda.max_memory_allocated() / 1024**3,
    "elapsed_seconds":
        time.perf_counter() - start,
    "test_dataset_used": False,
    "training_performed": False,
    "technical_accuracy_verified": False
}

(OUTPUT / "diagnostic_summary.json").write_text(
    json.dumps(summary, indent=2),
    encoding="utf-8"
)

assert len(results) == 100

print("\n===== CATEGORY REPORT =====")
print(json.dumps(category_report, indent=2))

print("\n===== FINAL STATUS =====")
print(json.dumps(summary, indent=2))

print("Training dataset diagnostic: COMPLETE")
print("Root cause analysis: PENDING")
print("Knowledge quality: NOT VERIFIED")
print("STAGE 7.9.1 DIAGNOSTIC: PASS")
