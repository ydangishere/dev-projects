import sys
import json
import math
import time
import hashlib
import traceback
from pathlib import Path

ROOT, SPLIT, MODEL, OUT = map(Path, sys.argv[1:5])

START = time.monotonic()
REPORT = OUT / "FINAL_EXECUTION_REPORT.txt"

status = "BLOCKED"
error = ""
metrics = {}
exit_code = 1

def log(message):
    print(message, flush=True)

def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024*1024), b""):
            h.update(block)
    return h.hexdigest()

def read_jsonl(path):
    with path.open("r", encoding="utf-8-sig") as f:
        return [json.loads(x) for x in f if x.strip()]

try:
    import torch

    from transformers import (
        AutoTokenizer,
        AutoModelForCausalLM,
        BitsAndBytesConfig,
        TrainingArguments,
        Trainer,
        set_seed
    )

    from peft import (
        LoraConfig,
        get_peft_model,
        prepare_model_for_kbit_training
    )

    # 1. Kiem tra moi truong va split hien co.
    log("========== DXA-FT V6 QLORA TRAINING ==========")

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is unavailable.")

    if not MODEL.is_dir():
        raise RuntimeError("Local base model not found.")

    metrics["GPU"] = torch.cuda.get_device_name(0)
    metrics["GPU VRAM GB"] = round(
        torch.cuda.get_device_properties(0).total_memory / 1024**3, 2
    )

    manifest = json.loads(
        (SPLIT / "SPLIT_MANIFEST.json").read_text(encoding="utf-8-sig")
    )

    if not manifest.get("status", "").startswith("PASS"):
        raise RuntimeError("Dataset split did not pass.")

    train_path = SPLIT / "train.jsonl"
    val_path = SPLIT / "validation.jsonl"

    hashes = {
        train_path: sha256(train_path),
        val_path: sha256(val_path)
    }

    train_rows = read_jsonl(train_path)
    val_rows = read_jsonl(val_path)

    metrics["Training QA"] = len(train_rows)
    metrics["Validation QA"] = len(val_rows)

    if len(train_rows) != 310 or len(val_rows) != 40:
        raise RuntimeError("Unexpected dataset counts.")

    set_seed(42)

    # 2. Load tokenizer local.
    tokenizer = AutoTokenizer.from_pretrained(
        str(MODEL),
        local_files_only=True,
        use_fast=True,
        trust_remote_code=False
    )

    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token

    tokenizer.padding_side = "right"

    MAX_LENGTH = 2048

    # 3. Chuyen QA thanh token.
    # Chi tinh loss tren cau tra loi cua assistant.
    # Khong cat bot cau tra loi va khong sinh them QA.

    def tokenize_record(row):
        messages = row["messages"]

        if not messages or messages[-1]["role"] != "assistant":
            raise ValueError("Final message must be assistant.")

        prefix = tokenizer.apply_chat_template(
            messages[:-1],
            tokenize=False,
            add_generation_prompt=True
        )

        full = tokenizer.apply_chat_template(
            messages,
            tokenize=False,
            add_generation_prompt=False
        )

        if not full.startswith(prefix):
            raise RuntimeError("Chat template boundary mismatch.")

        encoded = tokenizer(
            full,
            add_special_tokens=False,
            return_offsets_mapping=True,
            truncation=False
        )

        ids = encoded["input_ids"]
        offsets = encoded["offset_mapping"]

        labels = [
            token if start >= len(prefix) and end > start
            else -100
            for token, (start, end) in zip(ids, offsets)
        ]

        if not any(x != -100 for x in labels):
            raise RuntimeError("No assistant tokens available.")

        return {
            "input_ids": ids,
            "attention_mask": [1] * len(ids),
            "labels": labels
        }

    train_data = [
        tokenize_record(row)
        for row in train_rows
    ]

    val_data = [
        tokenize_record(row)
        for row in val_rows
    ]

    lengths = [
        len(row["input_ids"])
        for row in train_data + val_data
    ]

    metrics["Maximum sequence tokens"] = max(lengths)
    metrics["Average sequence tokens"] = round(
        sum(lengths) / len(lengths), 2
    )

    oversized = sum(x > MAX_LENGTH for x in lengths)
    metrics["Sequences exceeding token limit"] = oversized

    if oversized:
        raise RuntimeError(
            f"{oversized} sequences exceed {MAX_LENGTH} tokens. "
            "No answer truncated and no record dropped."
        )

    # 4. Dynamic padding.
    def collate(features):
        size = max(len(f["input_ids"]) for f in features)
        size = ((size + 7) // 8) * 8

        batch = {
            "input_ids": [],
            "attention_mask": [],
            "labels": []
        }

        for f in features:
            pad = size - len(f["input_ids"])

            batch["input_ids"].append(
                f["input_ids"] + [tokenizer.pad_token_id] * pad
            )

            batch["attention_mask"].append(
                f["attention_mask"] + [0] * pad
            )

            batch["labels"].append(
                f["labels"] + [-100] * pad
            )

        return {
            k: torch.tensor(v, dtype=torch.long)
            for k, v in batch.items()
        }

    # 5. Load base model 4-bit NF4.
    use_bf16 = torch.cuda.is_bf16_supported()

    dtype = (
        torch.bfloat16 if use_bf16
        else torch.float16
    )

    metrics["Compute dtype"] = str(dtype)

    quantization = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_use_double_quant=True,
        bnb_4bit_compute_dtype=dtype
    )

    log("Loading local base model...")

    model = AutoModelForCausalLM.from_pretrained(
        str(MODEL),
        local_files_only=True,
        quantization_config=quantization,
        torch_dtype=dtype,
        device_map={"": 0},
        trust_remote_code=False
    )

    model.config.use_cache = False

    model = prepare_model_for_kbit_training(
        model,
        use_gradient_checkpointing=True,
        gradient_checkpointing_kwargs={
            "use_reentrant": False
        }
    )

    # 6. Cau hinh LoRA moi, khong load adapter V5.
    lora_config = LoraConfig(
        r=8,
        lora_alpha=16,
        lora_dropout=0.05,
        bias="none",
        task_type="CAUSAL_LM",
        target_modules=[
            "q_proj",
            "k_proj",
            "v_proj",
            "o_proj",
            "gate_proj",
            "up_proj",
            "down_proj"
        ]
    )

    model = get_peft_model(model, lora_config)

    trainable, total = model.get_nb_trainable_parameters()

    metrics["Trainable parameters"] = trainable
    metrics["Total parameters"] = total
    metrics["Trainable percent"] = round(
        100 * trainable / total, 4
    )

    model.print_trainable_parameters()

    # 7. Cau hinh training.
    args = TrainingArguments(
        output_dir=str(OUT / "checkpoints"),
        num_train_epochs=2,
        per_device_train_batch_size=1,
        per_device_eval_batch_size=1,
        gradient_accumulation_steps=8,
        learning_rate=1e-4,
        lr_scheduler_type="cosine",
        warmup_ratio=0.05,
        weight_decay=0.01,
        max_grad_norm=0.3,
        optim="paged_adamw_8bit",
        bf16=use_bf16,
        fp16=not use_bf16,
        gradient_checkpointing=True,
        gradient_checkpointing_kwargs={
            "use_reentrant": False
        },
        eval_strategy="epoch",
        save_strategy="epoch",
        logging_steps=5,
        save_total_limit=2,
        load_best_model_at_end=True,
        metric_for_best_model="eval_loss",
        greater_is_better=False,
        prediction_loss_only=True,
        eval_accumulation_steps=1,
        report_to=[],
        remove_unused_columns=False,
        dataloader_num_workers=0,
        seed=42
    )

    trainer = Trainer(
        model=model,
        args=args,
        train_dataset=train_data,
        eval_dataset=val_data,
        data_collator=collate
    )

    # 8. Do validation loss truoc training.
    log("Measuring baseline validation loss...")

    baseline = trainer.evaluate()

    metrics["Baseline validation loss"] = float(
        baseline["eval_loss"]
    )

    if not math.isfinite(metrics["Baseline validation loss"]):
        raise RuntimeError("Non-finite baseline loss.")

    # 9. Thuc hien training moi.
    log("Starting V6 training: 310 QA, 2 epochs...")

    result = trainer.train()

    metrics["Training loss"] = float(
        result.training_loss
    )

    metrics["Training steps"] = int(
        trainer.state.global_step
    )

    metrics["Completed epochs"] = float(
        trainer.state.epoch or 0
    )

    # 10. Kiem tra validation loss sau training.
    final_eval = trainer.evaluate()

    metrics["Final validation loss"] = float(
        final_eval["eval_loss"]
    )

    metrics["Validation loss change"] = round(
        metrics["Final validation loss"]
        - metrics["Baseline validation loss"], 6
    )

    for key in (
        "Training loss",
        "Final validation loss"
    ):
        if not math.isfinite(metrics[key]):
            raise RuntimeError("Non-finite metric: " + key)

    if metrics["Completed epochs"] < 1.99:
        raise RuntimeError("Training did not complete both epochs.")

    # 11. Bao dam split dau vao khong thay doi.
    if any(sha256(p) != h for p, h in hashes.items()):
        raise RuntimeError("Input dataset changed.")

    metrics["Input dataset integrity"] = "PASS"

    # 12. Luu adapter moi.
    adapter_path = OUT / "adapter"

    trainer.save_model(str(adapter_path))
    tokenizer.save_pretrained(str(adapter_path))

    if not (adapter_path / "adapter_config.json").is_file():
        raise RuntimeError("Adapter config was not saved.")

    weights = [
        p for p in adapter_path.glob("adapter_model.*")
        if p.is_file() and p.stat().st_size > 0
    ]

    if not weights:
        raise RuntimeError("Adapter weights not found.")

    metrics["Adapter saved"] = str(adapter_path)

    metrics["Peak allocated VRAM GB"] = round(
        torch.cuda.max_memory_allocated() / 1024**3, 2
    )

    metrics["Peak reserved VRAM GB"] = round(
        torch.cuda.max_memory_reserved() / 1024**3, 2
    )

    # Luu lich su loss de xem nguy co overfitting.
    (OUT / "TRAINING_HISTORY.json").write_text(
        json.dumps(
            trainer.state.log_history,
            indent=2,
            default=str
        ),
        encoding="utf-8"
    )

    if metrics["Validation loss change"] < 0:
        metrics["Validation loss trend"] = "IMPROVED"
    else:
        metrics["Validation loss trend"] = "NOT IMPROVED"

    status = "PASS - TRAINING EXECUTION"
    exit_code = 0

except Exception as exc:
    error = repr(exc)
    traceback.print_exc()

finally:
    metrics["Duration minutes"] = round(
        (time.monotonic() - START) / 60, 2
    )

    manifest = {
        "project": "DXA-FT",
        "stage": "V6 QLoRA",
        "status": status,
        "error": error,
        "metrics": metrics,
        "quality_approved": False,
        "deployment_approved": False
    }

    (OUT / "TRAINING_MANIFEST.json").write_text(
        json.dumps(
            manifest,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    report = [
        "========== FINAL EXECUTION REPORT ==========",
        "Project: DXA-FT",
        "Task: V6 QLoRA Fine-tuning",
        "Execution status: " + status,
        "Error: " + (error or "NONE"),
        "",
        "TRAINING METRICS"
    ]

    report.extend(
        f"{k}: {v}"
        for k, v in metrics.items()
    )

    report.extend([
        "",
        "MODEL QUALITY",
        "QA evaluation: BYPASSED BY OWNER",
        "Answer correctness: NOT EVALUATED",
        "Independent evaluation: NOT ESTABLISHED",
        "Production quality approval: NO",
        "",
        "DATA AND SYSTEM INTEGRITY",
        "Reserved QA: NOT USED",
        "Test dataset: NOT LOADED",
        "Historical evaluation answers: NOT LOADED",
        "QA content rewritten: NO",
        "Semantic branch: NOT MODIFIED",
        "V5 adapter reused: NO",
        "Paid API: NOT USED",
        "Docker/API modified: NO",
        "Git commit/push: NOT RUN",
        "",
        "Output: " + str(OUT),
        "Next action: " + (
            "Evaluate V6 answers using the held-out evaluation plan"
            if exit_code == 0
            else "Resolve the reported execution error only"
        ),
        "========== END REPORT =========="
    ])

    REPORT.write_text(
        "\n".join(report),
        encoding="utf-8"
    )

sys.exit(exit_code)