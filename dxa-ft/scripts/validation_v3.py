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

ADAPTER = ROOT / "outputs/dxa-ft-v3/best_adapter"

DATA = ROOT / "data/splits/dataset_v3/validation.jsonl"

OUTPUT = ROOT / "data/evaluation/validation_v3"

OUTPUT.mkdir(parents=True, exist_ok=False)

print("===== V3 VALIDATION INFERENCE =====")

# Verify completed training and dataset integrity before loading any adapter.
from semantic_context_qa import sha
training = json.loads((ROOT / "outputs/dxa-ft-v3/training_summary.json").read_text(encoding="utf-8"))
manifest = json.loads((ROOT / "data/splits/dataset_v3/build_manifest.json").read_text(encoding="utf-8"))
assert training["execution_status"] == "PASS"
assert manifest["quality_status"] == "PASS"
assert sha(DATA) == manifest["held_out_hashes"]["validation"]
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
        "generated_tokens": len(new_tokens),
        "terminated_with_eos": int(new_tokens[-1]) == tokenizer.eos_token_id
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
    "best_epoch": training["best_epoch"],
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
print("V3 VALIDATION INFERENCE: PASS")


report = "\n".join([
    "========== FINAL EXECUTION REPORT ==========", "Project: DXA-FT; Agent: Codex",
    "Stage: V3 validation", "Task: Generate all six validation answers",
    "Execution status: PASS", "Quality status: NOT VERIFIED - semantic scoring pending",
    "Processed: 6/6 validation samples; held-out test unused", "Completed: 6 nonempty generations",
    "Errors: 0 generation errors", "Failure reason: None for generation",
    "Duration: " + str(sum(r["latency_seconds"] for r in results)) + " seconds generation only",
    "Output: data/evaluation/validation_v3",
    "Next action: Score every answer against evidence; 6/6 and zero serious hallucinations required. Stop before Stage 8.",
    "============================================", ""])
(OUTPUT / "inference_execution_report.txt").write_text(report, encoding="utf-8")
with (ROOT / "agent/PROJECT_STATE.md").open("a", encoding="utf-8") as f:
    f.write("\n\n## Latest verified execution - V3 validation inference, 2026-12-08\n\n" + report)
print(report)
