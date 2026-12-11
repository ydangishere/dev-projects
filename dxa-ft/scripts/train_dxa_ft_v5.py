import json
import math
import random
import time
import traceback
import warnings
from pathlib import Path

import torch

from transformers import (
    AutoTokenizer,
    AutoModelForCausalLM,
    BitsAndBytesConfig,
    get_cosine_schedule_with_warmup
)

from peft import (
    LoraConfig,
    get_peft_model,
    prepare_model_for_kbit_training
)

from bitsandbytes.optim import PagedAdamW8bit

# Xac dinh duong dan.
ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "configs/qlora_v5.json"
OUTPUT = ROOT / "outputs/dxa-ft-v5"

if OUTPUT.exists():
    raise FileExistsError("Refusing to overwrite an existing V5 run")

# This is the final permitted remediation cycle.
prior_scores = json.loads((ROOT / "data/evaluation/validation_v4/dual_semantic_scores.json").read_text(encoding="utf-8"))
assert prior_scores["quality_status"] == "FAIL"
START = time.perf_counter()

state = {
    "execution_status": "FAIL",
    "quality_status": "NOT EVALUATED",
    "failed_step": "Initialization",
    "failure_reason": None,
    "epochs_completed": 0,
    "optimizer_steps": 0,
    "early_stopping": False,
    "initial_validation_loss": None,
    "best_validation_loss": None,
    "best_epoch": None,
    "final_train_loss": None,
    "final_validation_loss": None,
    "peak_allocated_vram_gib": None,
    "warning_count": 0,
    "error_count": 0,
    "test_dataset_used": False,
    "epoch_history": []
}

warning_messages = []

# Thu thap canh bao de tong hop bao cao.
original_warning = warnings.showwarning

def capture_warning(message, category, filename,
                    lineno, file=None, line=None):

    warning_messages.append(str(message))

    original_warning(
        message, category, filename,
        lineno, file=file, line=line
    )

warnings.showwarning = capture_warning

# Luu trang thai sau moi epoch.
def save_state():

    OUTPUT.mkdir(parents=True, exist_ok=True)

    state["elapsed_seconds"] = (
        time.perf_counter() - START
    )

    state["warning_count"] = len(warning_messages)

    (OUTPUT / "training_summary.json").write_text(
        json.dumps(state, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

# Doc dataset JSONL.
def read_dataset(path):

    return [
        json.loads(line)
        for line in path.read_text(
            encoding="utf-8-sig"
        ).splitlines()
        if line.strip()
    ]

# Ham training chinh.
def main():

    state["failed_step"] = "Configuration"

    cfg = json.loads(
        CONFIG.read_text(encoding="utf-8-sig")
    )

    from semantic_context_qa import sha
    manifest = json.loads((ROOT / cfg["dataset_path"] / "build_manifest.json").read_text(encoding="utf-8"))
    assert manifest["quality_status"] == "PASS" and manifest["training_authorized"] is True
    assert sha(ROOT / cfg["dataset_path"] / "train.jsonl") == manifest["train_sha256"]
    assert sha(ROOT / cfg["dataset_path"] / "validation.jsonl") == manifest["held_out_hashes"]["validation"]
    assert cfg["model_path"] == "models/Qwen2.5-3B-Instruct"
    assert cfg["num_train_epochs"] == 10
    assert cfg["assistant_only_loss"] is True
    assert cfg["gradient_accumulation_steps"] == 4
    assert cfg["per_device_train_batch_size"] == 1

    OUTPUT.mkdir(parents=True, exist_ok=True)

    random.seed(cfg["seed"])
    torch.manual_seed(cfg["seed"])
    torch.cuda.manual_seed_all(cfg["seed"])

    assert torch.cuda.is_available()
    assert torch.cuda.is_bf16_supported()

    print("===== DXA-FT V5 TRAINING =====")
    print("GPU:", torch.cuda.get_device_name(0))

    # Luu cau hinh de tai lap thu nghiem.
    (OUTPUT / "training_config.json").write_text(
        json.dumps(cfg, indent=2),
        encoding="utf-8"
    )

    # Doc Training va Validation, khong doc Test.
    state["failed_step"] = "Dataset preparation"

    dataset = ROOT / cfg["dataset_path"]

    train_records = read_dataset(
        dataset / "train.jsonl"
    )

    val_records = read_dataset(
        dataset / "validation.jsonl"
    )

    assert len(train_records) == 100
    assert len(val_records) == 6

    train_ids = {r["case_id"] for r in train_records}
    val_ids = {r["case_id"] for r in val_records}

    assert len(train_ids) == 100
    assert len(val_ids) == 6
    assert not train_ids.intersection(val_ids)

    state["training_samples"] = len(train_records)
    state["validation_samples"] = len(val_records)

    # Load tokenizer tu Base Model.
    state["failed_step"] = "Tokenizer loading"

    model_path = ROOT / cfg["model_path"]

    tokenizer = AutoTokenizer.from_pretrained(
        model_path,
        local_files_only=True
    )

    # Tao input va mask chi tinh loss tren assistant.
    def prepare(record):

        messages = record["messages"]

        assert messages[-1]["role"] == "assistant"

        prompt = tokenizer.apply_chat_template(
            messages[:-1],
            tokenize=False,
            add_generation_prompt=True
        )

        full = tokenizer.apply_chat_template(
            messages,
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

        assert (
            len(prefix) < len(ids)
            <= cfg["max_seq_length"]
        )

        labels = (
            [-100] * len(prefix)
            + ids[len(prefix):]
        )

        return {
            "input_ids": ids,
            "labels": labels,
            "tokens": len(ids) - len(prefix)
        }

    train = [prepare(r) for r in train_records]
    val = [prepare(r) for r in val_records]

    print("Training samples:", len(train))
    print("Validation samples:", len(val))
    print("DATASET PREPARATION: PASS")

    # Load Base Model 4-bit.
    state["failed_step"] = "Base model loading"

    quant = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_compute_dtype=torch.bfloat16,
        bnb_4bit_use_double_quant=True
    )

    model = AutoModelForCausalLM.from_pretrained(
        model_path,
        quantization_config=quant,
        device_map={"": 0},
        torch_dtype=torch.bfloat16,
        local_files_only=True,
        trust_remote_code=False
    )

    # Chuan bi QLoRA.
    state["failed_step"] = "QLoRA initialization"

    model = prepare_model_for_kbit_training(
        model,
        use_gradient_checkpointing=True,
        gradient_checkpointing_kwargs={
            "use_reentrant": False
        }
    )

    model.config.use_cache = False

    lora = LoraConfig(
        r=cfg["lora_r"],
        lora_alpha=cfg["lora_alpha"],
        lora_dropout=cfg["lora_dropout"],
        bias=cfg["lora_bias"],
        target_modules=cfg["target_modules"],
        task_type="CAUSAL_LM"
    )

    # Fresh base model; no existing adapter loaded.
    model = get_peft_model(model, lora)

    params = [
        p for p in model.parameters()
        if p.requires_grad
    ]

    trainable = sum(p.numel() for p in params)

    assert trainable == 29933568

    state["trainable_parameters"] = trainable

    print("Trainable parameters:", trainable)

    # Khoi tao optimizer.
    optimizer = PagedAdamW8bit(
        params,
        lr=cfg["learning_rate"],
        weight_decay=cfg["weight_decay"]
    )

    accumulation = cfg["gradient_accumulation_steps"]

    steps_per_epoch = math.ceil(
        len(train) / accumulation
    )

    max_steps = (
        steps_per_epoch * cfg["num_train_epochs"]
    )

    scheduler = get_cosine_schedule_with_warmup(
        optimizer,
        num_warmup_steps=math.ceil(
            max_steps * cfg["warmup_ratio"]
        ),
        num_training_steps=max_steps
    )

    state["maximum_optimizer_steps"] = max_steps

    # Chuyen tung mau sang GPU.
    def to_gpu(sample):

        x = torch.tensor(
            [sample["input_ids"]],
            device="cuda"
        )

        y = torch.tensor(
            [sample["labels"]],
            device="cuda"
        )

        return {
            "input_ids": x,
            "labels": y,
            "attention_mask": torch.ones_like(x)
        }

    # Tinh Validation Loss theo so token.
    def evaluate():

        model.eval()

        total_loss = 0.0
        total_tokens = 0

        with torch.inference_mode():

            for sample in val:

                loss = model(
                    **to_gpu(sample),
                    use_cache=False
                ).loss.item()

                assert math.isfinite(loss)

                total_loss += (
                    loss * sample["tokens"]
                )

                total_tokens += sample["tokens"]

        model.train()

        return total_loss / total_tokens

    # Luu Adapter va tokenizer.
    def save_adapter(folder):

        folder.mkdir(parents=True, exist_ok=True)

        model.save_pretrained(
            folder,
            safe_serialization=True
        )

        tokenizer.save_pretrained(folder)

        assert (
            folder / "adapter_model.safetensors"
        ).is_file()

        assert (
            folder / "adapter_config.json"
        ).is_file()

    # Do Validation Loss truoc training.
    state["failed_step"] = "Initial validation"

    initial = evaluate()

    state["initial_validation_loss"] = initial

    print("Initial validation loss:", initial)

    best_loss = float("inf")
    significant_best = initial
    patience_count = 0

    torch.cuda.reset_peak_memory_stats()

    training_start = time.perf_counter()

    # Bat dau training.
    for epoch in range(
        1, cfg["num_train_epochs"] + 1
    ):

        state["failed_step"] = f"Training epoch {epoch}"

        model.train()

        order = list(range(len(train)))
        random.shuffle(order)

        epoch_loss = 0.0
        epoch_tokens = 0

        print(
            f"\n===== EPOCH {epoch}/10 =====",
            flush=True
        )

        # Gradient accumulation theo so token.
        for offset in range(
            0, len(order), accumulation
        ):

            group = [
                train[i]
                for i in order[
                    offset:offset + accumulation
                ]
            ]

            group_tokens = sum(
                s["tokens"] for s in group
            )

            optimizer.zero_grad(set_to_none=True)

            group_loss = 0.0

            for sample in group:

                loss = model(
                    **to_gpu(sample),
                    use_cache=False
                ).loss

                assert torch.isfinite(loss).item()

                weight = (
                    sample["tokens"] / group_tokens
                )

                (loss * weight).backward()

                group_loss += (
                    loss.detach().item()
                    * sample["tokens"]
                )

            # Kiem tra gradient truoc optimizer step.
            grad_norm = torch.nn.utils.clip_grad_norm_(
                params,
                cfg["max_grad_norm"],
                error_if_nonfinite=True
            )

            optimizer.step()
            scheduler.step()

            state["optimizer_steps"] += 1

            step = state["optimizer_steps"]

            epoch_loss += group_loss
            epoch_tokens += group_tokens

            step_loss = group_loss / group_tokens

            elapsed = (
                time.perf_counter() - training_start
            )

            eta = (
                elapsed / step
                * (max_steps - step)
            )

            step_result = {
                "epoch": epoch,
                "step": step,
                "loss": step_loss,
                "learning_rate":
                    optimizer.param_groups[0]["lr"],
                "gradient_norm": float(grad_norm)
            }

            with (
                OUTPUT / "training_steps.jsonl"
            ).open("a", encoding="utf-8") as f:

                f.write(
                    json.dumps(step_result) + "\n"
                )

            print(
                f"Step {step}/{max_steps} | "
                f"Loss: {step_loss:.4f} | "
                f"ETA max: {eta / 60:.1f} min",
                flush=True
            )

        # Danh gia sau moi epoch.
        state["failed_step"] = f"Validation epoch {epoch}"

        train_loss = epoch_loss / epoch_tokens
        val_loss = evaluate()

        metrics = {
            "epoch": epoch,
            "train_loss": train_loss,
            "validation_loss": val_loss,
            "optimizer_steps": state["optimizer_steps"]
        }

        state["epoch_history"].append(metrics)

        state["epochs_completed"] = epoch
        state["final_train_loss"] = train_loss
        state["final_validation_loss"] = val_loss

        # Luu checkpoint.
        state["failed_step"] = f"Checkpoint epoch {epoch}"

        checkpoint = OUTPUT / f"checkpoint-epoch-{epoch}"

        save_adapter(checkpoint)

        (checkpoint / "metrics.json").write_text(
            json.dumps(metrics, indent=2),
            encoding="utf-8"
        )

        # Luon luu Adapter co Validation Loss thap nhat.
        if val_loss < best_loss:

            save_adapter(OUTPUT / "best_adapter")

            best_loss = val_loss

            state["best_validation_loss"] = best_loss
            state["best_epoch"] = epoch

            print("BEST ADAPTER UPDATED")

        # Early Stopping voi min_delta = 0.01.
        if (
            significant_best - val_loss
            >= cfg["early_stopping_min_delta"]
        ):

            significant_best = val_loss
            patience_count = 0

        else:

            patience_count += 1

        state["early_stopping_counter"] = patience_count

        state["peak_allocated_vram_gib"] = (
            torch.cuda.max_memory_allocated()
            / 1024**3
        )

        save_state()

        print("\n===== EPOCH SUMMARY =====")
        print(json.dumps(metrics, indent=2))

        print(
            "Early stopping counter:",
            patience_count,
            "/",
            cfg["early_stopping_patience"]
        )

        # Dung khi Validation Loss khong cai thien.
        if (
            patience_count
            >= cfg["early_stopping_patience"]
        ):

            state["early_stopping"] = True

            print("EARLY STOPPING ACTIVATED")

            break

    # Luu Adapter cua epoch cuoi.
    state["failed_step"] = "Final adapter saving"

    save_adapter(OUTPUT / "final_adapter")

    # Kiem tra ket qua training.
    state["failed_step"] = "Final verification"

    assert state["epochs_completed"] > 0

    assert state["optimizer_steps"] == (
        state["epochs_completed"] * steps_per_epoch
    )

    assert state["best_epoch"] is not None

    assert math.isfinite(
        state["best_validation_loss"]
    )

    assert (
        OUTPUT / "best_adapter/adapter_model.safetensors"
    ).is_file()

    state["execution_status"] = "PASS"
    state["failed_step"] = None

# Xu ly loi va luu bao cao du da thanh cong hay that bai.
try:

    main()

except BaseException as error:

    state["execution_status"] = "FAIL"

    state["failure_reason"] = (
        f"{type(error).__name__}: {error}"
    )

    state["error_count"] = 1

    traceback.print_exc()

finally:

    if torch.cuda.is_available():

        state["peak_allocated_vram_gib"] = (
            torch.cuda.max_memory_allocated()
            / 1024**3
        )

    save_state()
    report = "\n".join([
        "========== FINAL EXECUTION REPORT ==========",
        "Project: DXA-FT; Agent: Codex", "Stage: V5 QLoRA training",
        "Task: Fresh-base local training with validation early stopping",
        "Execution status: " + state["execution_status"],
        "Quality status: NOT EVALUATED - validation answer review required",
        "Processed: 100 training samples; 6 validation samples for loss only; no test",
        "Completed: " + str(state["epochs_completed"]) + " epochs; " + str(state["optimizer_steps"]) + " optimizer steps",
        "Errors: " + str(state["error_count"]),
        "Failure reason: " + str(state["failure_reason"]),
        "Duration: " + str(state["elapsed_seconds"]) + " seconds",
        "Output: outputs/dxa-ft-v5",
        "Next action: Evaluate all six validation answers if execution passed; otherwise diagnose error. Stage 8 remains blocked.",
        "============================================", ""])
    (OUTPUT / "final_execution_report.txt").write_text(report, encoding="utf-8")
    with (ROOT / "agent/PROJECT_STATE.md").open("a", encoding="utf-8") as sf:
        sf.write("\n\n## Latest verified execution - V5 training, 2026-12-08\n\n" + report)
    print(report, flush=True)

    (OUTPUT / "warnings.json").write_text(
        json.dumps(
            warning_messages,
            ensure_ascii=False,
            indent=2
        ),
        encoding="utf-8"
    )

    print(
        "PYTHON EXECUTION STATUS:",
        state["execution_status"],
        flush=True
    )

raise SystemExit(
    0 if state["execution_status"] == "PASS" else 1
)
