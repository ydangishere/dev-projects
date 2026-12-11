import sys
import json
import platform
import importlib
from pathlib import Path
from importlib.metadata import version

# Xác định thư mục dự án.
ROOT = Path(__file__).resolve().parents[1]

print("===== DXA-FT STAGE 7.1 =====")

# Kiểm tra hệ điều hành và Python.
print("\n===== SYSTEM =====")
print("OS:", platform.platform())
print("Python:", sys.version)
print("Executable:", sys.executable)

# Kiểm tra các thư viện Fine-tuning.
print("\n===== LIBRARIES =====")

packages = [
    "torch",
    "transformers",
    "datasets",
    "accelerate",
    "peft",
    "bitsandbytes",
    "trl",
    "safetensors",
    "sentencepiece",
    "huggingface-hub",
    "psutil",
]

for package in packages:
    try:
        print(package, ":", version(package))
    except Exception:
        print(package, ": NOT INSTALLED")

# Kiểm tra RAM.
print("\n===== RAM =====")

try:
    import psutil
    ram = psutil.virtual_memory()
    print("Total RAM GB:", round(ram.total / 1024**3, 2))
    print("Available RAM GB:", round(ram.available / 1024**3, 2))
except ImportError:
    print("RAM check unavailable: psutil missing")

# Kiểm tra dung lượng ổ đĩa.
print("\n===== DISK =====")

import shutil

disk = shutil.disk_usage(ROOT)
print("Free disk GB:", round(disk.free / 1024**3, 2))

# Kiểm tra PyTorch và CUDA.
print("\n===== PYTORCH AND CUDA =====")

cuda_ok = False
bnb_ok = False
dataset_ok = True

try:
    import torch

    print("PyTorch:", torch.__version__)
    print("PyTorch CUDA:", torch.version.cuda)
    print("CUDA available:", torch.cuda.is_available())

    if torch.cuda.is_available():

        # Đọc thông tin GPU.
        props = torch.cuda.get_device_properties(0)

        print("GPU:", props.name)
        print("VRAM GB:", round(props.total_memory / 1024**3, 2))
        print("Compute capability:", torch.cuda.get_device_capability(0))
        print("BF16 supported:", torch.cuda.is_bf16_supported())

        # Kiểm tra VRAM còn trống.
        free, total = torch.cuda.mem_get_info()

        print("Free VRAM GB:", round(free / 1024**3, 2))

        # Thực hiện phép tính thử trên GPU.
        x = torch.randn(128, 128, device="cuda")
        y = x @ x

        torch.cuda.synchronize()

        cuda_ok = bool(torch.isfinite(y).all().item())

        print("CUDA computation:", "PASS" if cuda_ok else "FAIL")

        del x, y
        torch.cuda.empty_cache()

except Exception as e:
    print("CUDA ERROR:", repr(e))

# Kiểm tra bitsandbytes 4-bit thực tế.
print("\n===== QLORA 4-BIT BACKEND =====")

if cuda_ok:
    try:
        import bitsandbytes as bnb

        # Tạo lớp Linear lượng tử hóa NF4.
        layer = bnb.nn.Linear4bit(
            128,
            128,
            bias=False,
            compute_dtype=torch.float16,
            quant_type="nf4"
        ).to("cuda")

        # Tạo tensor thử nghiệm.
        x = torch.randn(
            2, 128,
            device="cuda",
            dtype=torch.float16
        )

        # Kiểm tra forward và backward.
        x.requires_grad_(True)

        y = layer(x)
        y.float().mean().backward()

        torch.cuda.synchronize()

        bnb_ok = (
            bool(torch.isfinite(y).all().item())
            and x.grad is not None
            and bool(torch.isfinite(x.grad).all().item())
        )

        print("NF4 forward/backward:", "PASS" if bnb_ok else "FAIL")

        del layer, x, y
        torch.cuda.empty_cache()

    except Exception as e:
        print("4-bit backend:", "NOT READY")
        print("Reason:", repr(e))
else:
    print("Skipped: CUDA not ready")

# Kiểm tra khả năng import thư viện training.
print("\n===== TRAINING LIBRARY IMPORTS =====")

imports_ok = True

for name in [
    "transformers",
    "datasets",
    "accelerate",
    "peft",
    "trl"
]:
    try:
        importlib.import_module(name)
        print(name, ": PASS")
    except Exception as e:
        imports_ok = False
        print(name, ": NOT READY", repr(e))

# Kiểm tra dataset đã chia.
print("\n===== DATASET FILES =====")

folder = ROOT / "data/splits/stage_6_3"

expected = {
    "train.jsonl": 100,
    "validation.jsonl": 6,
    "test.jsonl": 6,
}

# Đọc và kiểm tra từng file JSONL.
for filename, target in expected.items():

    path = folder / filename

    try:
        with path.open(encoding="utf-8-sig") as f:
            rows = [
                json.loads(line)
                for line in f
                if line.strip()
            ]

        valid = (
            len(rows) == target
            and len({r["case_id"] for r in rows}) == target
            and all(
                isinstance(r["question"], str)
                and isinstance(r["answer"], str)
                and r["question"].strip()
                and r["answer"].strip()
                for r in rows
            )
        )

        dataset_ok = dataset_ok and valid

        print(
            filename,
            len(rows),
            "PASS" if valid else "FAIL"
        )

    except Exception as e:
        dataset_ok = False
        print(filename, "ERROR:", repr(e))

# Tổng hợp trạng thái môi trường.
print("\n===== FINAL STATUS =====")

print("CUDA:", "PASS" if cuda_ok else "FAIL")
print("NF4 backend:", "PASS" if bnb_ok else "NOT READY")
print("Training imports:", "PASS" if imports_ok else "NOT READY")
print("Dataset:", "PASS" if dataset_ok else "FAIL")

if cuda_ok and bnb_ok and dataset_ok and imports_ok:
    print("QLORA ENVIRONMENT: PRELIMINARY READY")
else:
    print("QLORA ENVIRONMENT: SETUP REQUIRED")

print("Model downloaded: NO")
print("Training performed: NO")
print("STAGE 7.1 AUDIT: COMPLETE")
