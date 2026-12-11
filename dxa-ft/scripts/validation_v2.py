import json
import time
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

ADAPTER = ROOT / "outputs/dxa-ft-v2/best_adapter"

DATA = ROOT / "data/splits/stage_7_4_2/validation.jsonl"

OUTPUT = ROOT / "data/evaluation/validation_v2"

OUTPUT.mkdir(parents=True, exist_ok=True)

print("===== STAGE 7.9.4 VALIDATION RE-EVALUATION =====")

# Kiem tra file Adapter.
assert (ADAPTER / "adapter_config.json").is_file()
assert (ADAPTER / "adapter_model.safetensors").is_file()

# Load tokenizer.
tokenizer = AutoTokenizer.from_pretrained(
    ADAPTER,
    local_files_only=True
)

# Cau hinh quantization giong Baseline.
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

print("BASE MODEL LOAD: PASS")

# Gan LoRA Adapter da Fine-tuning.
model = PeftModel.from_pretrained(
    base,
    ADAPTER,
    is_trainable=False
)

# Chuyen sang che do Inference.
model.eval()
model.config.use_cache = True

assert not any(
    p.requires_grad for p in model.parameters()
)

print("LORA ADAPTER LOAD: PASS")
print("INFERENCE MODE: PASS")

# Doc Validation Dataset.
records = [
    json.loads(line)
    for line in DATA.read_text(
        encoding="utf-8-sig"
    ).splitlines()
    if line.strip()
]

assert len(records) == 6

results = []

torch.cuda.reset_peak_memory_stats()

# Chay tung cau hoi Validation.
for index, record in enumerate(records, 1):

    # Loai bo Ground Truth khoi prompt.
    messages = record["messages"][:-1]

    prompt = tokenizer.apply_chat_template(
        messages,
        tokenize=False,
        add_generation_prompt=True
    )

    # Tokenize cau hoi.
    inputs = tokenizer(
        prompt,
        return_tensors="pt",
        add_special_tokens=False
    ).to("cuda")

    torch.cuda.synchronize()
    start = time.perf_counter()

    # Sinh cau tra loi.
    with torch.inference_mode():

        generated = model.generate(
            **inputs,
            max_new_tokens=512,
            do_sample=False,
            pad_token_id=tokenizer.eos_token_id
        )

    torch.cuda.synchronize()

    latency = time.perf_counter() - start

    # Chi lay token moi duoc sinh ra.
    new_tokens = generated[
        0, inputs["input_ids"].shape[1]:
    ]

    answer = tokenizer.decode(
        new_tokens,
        skip_special_tokens=True
    ).strip()

    assert answer, "EMPTY ANSWER"

    # Luu ket qua.
    result = {
        "case_id": record["case_id"],
        "category": record["category"],
        "question": record["question"],
        "ground_truth": record["answer"],
        "fine_tuned_answer": answer,
        "latency_seconds": latency,
        "generated_tokens": len(new_tokens)
    }

    results.append(result)

    # Luu sau moi cau hoi.
    (OUTPUT / "validation_results.json").write_text(
        json.dumps(
            results,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    # Hien thi cau hoi va cau tra loi.
    print(f"\n===== CASE {index}/6 =====")
    print("Case ID:", record["case_id"])
    print("Category:", record["category"])
    print("Question:", record["question"])
    print("Ground truth:", record["answer"])
    print("Fine-tuned answer:", answer)
    print("Latency:", round(latency, 2), "seconds")
    print("Generated tokens:", len(new_tokens))
    print("GENERATION: PASS", flush=True)

# Tong hop ket qua.
assert len(results) == 6

avg_latency = sum(
    r["latency_seconds"] for r in results
) / len(results)

summary = {
    "adapter": "best_adapter",
    "best_epoch": 2,
    "validation_samples": len(results),
    "successful_generations": len(results),
    "average_latency_seconds": avg_latency,
    "peak_allocated_vram_gib":
        torch.cuda.max_memory_allocated() / 1024**3,
    "test_dataset_used": False,
    "accuracy_scored": False,
    "training_performed": False
}

(OUTPUT / "inference_summary.json").write_text(
    json.dumps(summary, indent=2),
    encoding="utf-8"
)

print("\n===== FINAL STATUS =====")
print(json.dumps(summary, indent=2))
print("Base model load: PASS")
print("LoRA adapter load: PASS")
print("Validation inference: PASS")
print("STAGE 7.9.4 VALIDATION RE-EVALUATION: PASS")

