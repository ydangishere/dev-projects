import json
import math
import random
import time
from pathlib import Path

import torch
import bitsandbytes as bnb

from transformers import (
    AutoModelForCausalLM,
    AutoTokenizer,
    BitsAndBytesConfig,
    get_scheduler,
    set_seed
)

from peft import (
    LoraConfig,
    get_peft_model,
    prepare_model_for_kbit_training
)

# Doc cau hinh QLoRA.
ROOT = Path(__file__).resolve().parents[1]

cfg = json.loads(
    (ROOT / "configs/qlora_v1.json").read_text(
        encoding="utf-8-sig"
    )
)

MODEL = ROOT / cfg["model_path"]
DATA = ROOT / cfg["dataset_path"]
OUTPUT = ROOT / cfg["output_dir"]

# Bao ve ket qua training cu.
if OUTPUT.exists() and any(OUTPUT.iterdir()):
    raise RuntimeError("OUTPUT DIRECTORY IS NOT EMPTY")

# Thiet lap seed.
set_seed(cfg["seed"])

# Kiem tra GPU.
assert torch.cuda.is_available()
assert torch.cuda.is_bf16_supported()

print("===== STAGE 7.7 FULL TRAINING =====", flush=True)
print("GPU:", torch.cuda.get_device_name(0))

# Load tokenizer.
tokenizer = AutoTokenizer.from_pretrained(
    MODEL,
    local_files_only=True
)

# Cau hinh quantization 4-bit.
quant = BitsAndBytesConfig(
    load_in_4bit=True,
    bnb_4bit_quant_type="nf4",
    bnb_4bit_compute_dtype=torch.bfloat16,
    bnb_4bit_use_double_quant=True
)

# Load Base Model.
model = AutoModelForCausalLM.from_pretrained(
    MODEL,
    quantization_config=quant,
    device_map={"": 0},
    torch_dtype=torch.bfloat16,
    local_files_only=True
)

model.config.use_cache = False

# Chuan bi model cho QLoRA.
model = prepare_model_for_kbit_training(
    model,
    use_gradient_checkpointing=True,
    gradient_checkpointing_kwargs={
        "use_reentrant": False
    }
)

# Khoi tao LoRA Adapter.
lora = LoraConfig(
    r=cfg["lora_r"],
    lora_alpha=cfg["lora_alpha"],
    lora_dropout=cfg["lora_dropout"],
    target_modules=cfg["target_modules"],
    bias=cfg["lora_bias"],
    task_type="CAUSAL_LM"
)

model = get_peft_model(model, lora)
model.print_trainable_parameters()

# Chi cho phep cap nhat LoRA.
trainable = [
    (n, p)
    for n, p in model.named_parameters()
    if p.requires_grad
]

assert trainable
assert all("lora_" in n for n, p in trainable)

params = [p for n, p in trainable]

print("LORA INITIALIZATION: PASS", flush=True)

# Doc dataset.
def load_split(name):
    return [
        json.loads(line)
        for line in (DATA / f"{name}.jsonl").read_text(
            encoding="utf-8-sig"
        ).splitlines()
        if line.strip()
    ]

# Chi tinh loss tren cau tra loi Assistant.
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
        prompt, add_special_tokens=False
    )["input_ids"]

    ids = tokenizer(
        full, add_special_tokens=False
    )["input_ids"]

    assert ids[:len(prefix)] == prefix
    assert len(prefix) < len(ids) <= cfg["max_seq_length"]

    labels = [-100] * len(prefix) + ids[len(prefix):]

    return ids, labels

# Chi doc Train va Validation, khong doc Test.
train = [prepare(r) for r in load_split("train")]
val = [prepare(r) for r in load_split("validation")]

assert len(train) == 100
assert len(val) == 6

print("Training samples:", len(train))
print("Validation samples:", len(val))
print("DATASET PREPARATION: PASS", flush=True)

# Chuyen du lieu vao GPU.
def batch(record):
    ids, labels = record

    x = torch.tensor([ids], device="cuda")
    y = torch.tensor([labels], device="cuda")

    return {
        "input_ids": x,
        "attention_mask": torch.ones_like(x),
        "labels": y
    }

# Dem token duoc giam sat.
def count(record):
    return sum(x != -100 for x in record[1][1:])

# Khoi tao optimizer.
optimizer = bnb.optim.PagedAdamW8bit(
    params,
    lr=cfg["learning_rate"],
    weight_decay=cfg["weight_decay"]
)

# Tinh so buoc training.
epochs = cfg["num_train_epochs"]
accum = cfg["gradient_accumulation_steps"]
total = math.ceil(len(train) / accum) * epochs

# Khoi tao learning rate scheduler.
scheduler = get_scheduler(
    cfg["lr_scheduler_type"],
    optimizer=optimizer,
    num_warmup_steps=math.ceil(
        total * cfg["warmup_ratio"]
    ),
    num_training_steps=total
)

# Ham tinh Validation Loss.
def evaluate():
    model.eval()
    loss_sum = 0.0
    tokens = 0

    with torch.inference_mode():
        for record in val:
            with torch.autocast(
                "cuda", dtype=torch.bfloat16
            ):
                loss = model(**batch(record)).loss

            assert torch.isfinite(loss).item()

            loss_sum += loss.item() * count(record)
            tokens += count(record)

    model.train()
    return loss_sum / tokens

# Tao thu muc output.
OUTPUT.mkdir(parents=True, exist_ok=True)

# Luu cau hinh training.
(OUTPUT / "training_config.json").write_text(
    json.dumps(cfg, indent=2),
    encoding="utf-8"
)

# Khoi tao thong ke.
step = 0
best = float("inf")
best_epoch = None
history = []

torch.cuda.reset_peak_memory_stats()
start = time.perf_counter()

# Danh gia model truoc training.
initial = evaluate()

print("Initial validation loss:", initial, flush=True)

# Bat dau Full Fine-tuning.
for epoch in range(1, epochs + 1):

    model.train()
    random.shuffle(train)

    epoch_loss = 0.0
    epoch_tokens = 0

    print(f"\n===== EPOCH {epoch}/{epochs} =====", flush=True)

    # Xu ly tung nhom gradient accumulation.
    for offset in range(0, len(train), accum):

        group = train[offset:offset + accum]
        group_tokens = sum(count(r) for r in group)
        group_loss = 0.0

        optimizer.zero_grad(set_to_none=True)

        # Forward va Backward Pass.
        for record in group:

            with torch.autocast(
                "cuda", dtype=torch.bfloat16
            ):
                output = model(**batch(record))
                loss = output.loss

            assert torch.isfinite(loss).item()

            n = count(record)

            group_loss += loss.item() * n
            epoch_loss += loss.item() * n
            epoch_tokens += n

            # Tich luy gradient theo so token.
            (loss * n / group_tokens).backward()

            del output, loss

        # Kiem tra gradient.
        norm = torch.nn.utils.clip_grad_norm_(
            params, cfg["max_grad_norm"]
        )

        assert torch.isfinite(norm).item()

        # Cap nhat trong so LoRA.
        optimizer.step()
        scheduler.step()

        step += 1

        entry = {
            "epoch": epoch,
            "step": step,
            "loss": group_loss / group_tokens,
            "learning_rate": scheduler.get_last_lr()[0],
            "gradient_norm": norm.item()
        }

        # Luu log tung optimizer step.
        with (OUTPUT / "training_steps.jsonl").open(
            "a", encoding="utf-8"
        ) as f:
            f.write(json.dumps(entry) + "\n")

        print(
            f"Step {step}/{total} | "
            f"Loss: {entry['loss']:.6f}",
            flush=True
        )

    # Danh gia sau moi Epoch.
    train_loss = epoch_loss / epoch_tokens
    val_loss = evaluate()

    metrics = {
        "epoch": epoch,
        "train_loss": train_loss,
        "validation_loss": val_loss,
        "optimizer_steps": step
    }

    history.append(metrics)

    print("\n===== EPOCH SUMMARY =====")
    print(json.dumps(metrics, indent=2))

    # Luu checkpoint.
    checkpoint = OUTPUT / f"checkpoint-epoch-{epoch}"

    model.save_pretrained(
        checkpoint, safe_serialization=True
    )

    tokenizer.save_pretrained(checkpoint)

    (checkpoint / "metrics.json").write_text(
        json.dumps(metrics, indent=2),
        encoding="utf-8"
    )

    # Luu Adapter tot nhat.
    if val_loss < best:

        best = val_loss
        best_epoch = epoch

        model.save_pretrained(
            OUTPUT / "best_adapter",
            safe_serialization=True
        )

        tokenizer.save_pretrained(
            OUTPUT / "best_adapter"
        )

        print("BEST ADAPTER UPDATED", flush=True)

# Luu Adapter cuoi cung.
model.save_pretrained(
    OUTPUT / "final_adapter",
    safe_serialization=True
)

tokenizer.save_pretrained(
    OUTPUT / "final_adapter"
)

# Xac minh ket qua.
assert step == total

for name in ["best_adapter", "final_adapter"]:
    assert (
        OUTPUT / name / "adapter_model.safetensors"
    ).is_file()

torch.cuda.synchronize()

# Tao bao cao training.
summary = {
    "epochs": epochs,
    "training_samples": len(train),
    "validation_samples": len(val),
    "optimizer_steps": step,
    "initial_validation_loss": initial,
    "best_validation_loss": best,
    "best_epoch": best_epoch,
    "epoch_history": history,
    "peak_allocated_vram_gib":
        torch.cuda.max_memory_allocated() / 1024**3,
    "peak_reserved_vram_gib":
        torch.cuda.max_memory_reserved() / 1024**3,
    "elapsed_seconds": time.perf_counter() - start,
    "test_dataset_used": False
}

(OUTPUT / "training_summary.json").write_text(
    json.dumps(summary, indent=2),
    encoding="utf-8"
)

print("\n===== FINAL STATUS =====")
print(json.dumps(summary, indent=2))
print("Full training performed: YES")
print("Final adapter saved: YES")
print("Best adapter saved: YES")
print("STAGE 7.7 FULL TRAINING: PASS")
