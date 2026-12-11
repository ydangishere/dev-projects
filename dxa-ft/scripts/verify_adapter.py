import json
import math
import hashlib
from pathlib import Path

import torch
from safetensors import safe_open

# Xac dinh thu muc du an.
ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "outputs/dxa-ft-v1"

print("===== STAGE 7.8 ADAPTER VERIFICATION =====")

# Doc bao cao training.
summary = json.loads(
    (OUTPUT / "training_summary.json").read_text(
        encoding="utf-8"
    )
)

# Kiem tra training da hoan thanh.
assert summary["epochs"] == 3
assert summary["optimizer_steps"] == 75
assert summary["training_samples"] == 100
assert summary["validation_samples"] == 6
assert summary["test_dataset_used"] is False

print("TRAINING SUMMARY: PASS")

# Doc log optimizer.
steps = [
    json.loads(line)
    for line in (OUTPUT / "training_steps.jsonl")
    .read_text(encoding="utf-8").splitlines()
    if line.strip()
]

# Kiem tra 75 optimizer steps.
assert len(steps) == 75
assert [s["step"] for s in steps] == list(range(1, 76))
assert all(math.isfinite(s["loss"]) for s in steps)
assert all(math.isfinite(s["gradient_norm"]) for s in steps)

print("OPTIMIZER STEPS: PASS")

# Danh sach Adapter can kiem tra.
folders = [
    "checkpoint-epoch-1",
    "checkpoint-epoch-2",
    "checkpoint-epoch-3",
    "best_adapter",
    "final_adapter"
]

hashes = {}

# Kiem tra tung Adapter.
for name in folders:

    folder = OUTPUT / name

    print(f"\n===== {name} =====")

    config_file = folder / "adapter_config.json"
    weights_file = folder / "adapter_model.safetensors"

    # Kiem tra file bat buoc.
    assert config_file.is_file(), str(config_file)
    assert weights_file.is_file(), str(weights_file)
    assert (folder / "tokenizer_config.json").is_file()

    # Kiem tra cau hinh LoRA.
    config = json.loads(
        config_file.read_text(encoding="utf-8")
    )

    assert config["peft_type"] == "LORA"
    assert config["r"] == 16
    assert config["lora_alpha"] == 32

    total_params = 0
    tensor_count = 0
    nonzero_b = 0

    # Doc va kiem tra trong so.
    with safe_open(
        str(weights_file),
        framework="pt",
        device="cpu"
    ) as f:

        for key in f.keys():

            tensor = f.get_tensor(key)

            # Kiem tra NaN va Infinity.
            assert torch.isfinite(tensor).all().item(), key

            # Chi chap nhan trong so LoRA.
            assert "lora_" in key, key

            total_params += tensor.numel()
            tensor_count += 1

            # Kiem tra LoRA B da duoc cap nhat.
            if "lora_B" in key:
                if torch.count_nonzero(tensor).item() > 0:
                    nonzero_b += 1

    # Xac minh so luong trong so.
    assert tensor_count == 504
    assert total_params == 29933568
    assert nonzero_b > 0

    # Tinh SHA256 cua Adapter.
    hashes[name] = hashlib.sha256(
        weights_file.read_bytes()
    ).hexdigest()

    print("Adapter configuration: PASS")
    print("Tensor integrity: PASS")
    print("LoRA tensors:", tensor_count)
    print("LoRA parameters:", total_params)
    print("Nonzero LoRA B tensors:", nonzero_b)
    print(
        "Adapter size MiB:",
        round(weights_file.stat().st_size / 1024**2, 2)
    )
    print("SHA256:", hashes[name])
    print("STATUS: PASS")

# Xac minh Best Epoch.
history = summary["epoch_history"]

best = min(
    history,
    key=lambda item: item["validation_loss"]
)

assert best["epoch"] == summary["best_epoch"]

assert math.isclose(
    best["validation_loss"],
    summary["best_validation_loss"]
)

# So sanh Best Adapter voi checkpoint tuong ung.
best_checkpoint = f"checkpoint-epoch-{best['epoch']}"

assert hashes["best_adapter"] == hashes[best_checkpoint]

# So sanh Final Adapter voi checkpoint cuoi.
assert hashes["final_adapter"] == hashes["checkpoint-epoch-3"]

print("\n===== FINAL STATUS =====")
print("Training summary: PASS")
print("Optimizer steps: PASS")
print("Checkpoints verified: 3/3")
print("Best adapter: PASS")
print("Final adapter: PASS")
print("SHA256 consistency: PASS")
print("Best epoch:", best["epoch"])
print("Best validation loss:", best["validation_loss"])
print("Test dataset used: NO")
print("STAGE 7.8 ADAPTER VERIFICATION: PASS")
