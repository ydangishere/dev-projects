import json
import time
import torch
import bitsandbytes as bnb

from pathlib import Path
from transformers import (
    AutoTokenizer,
    AutoModelForCausalLM,
    BitsAndBytesConfig,
    set_seed
)
from peft import (
    LoraConfig,
    get_peft_model,
    prepare_model_for_kbit_training
)

# Đọc cấu hình QLoRA.
ROOT = Path(__file__).resolve().parents[1]

cfg = json.loads(
    (ROOT / "configs/qlora_v1.json").read_text(
        encoding="utf-8-sig"
    )
)

MODEL = ROOT / cfg["model_path"]
DATA = ROOT / cfg["dataset_path"] / "train.jsonl"

# Thiết lập seed để tái lập thử nghiệm.
set_seed(cfg["seed"])

print("===== DXA-FT STAGE 7.6.3 =====", flush=True)

assert torch.cuda.is_available()

# Cấu hình quantization NF4.
quantization = BitsAndBytesConfig(
    load_in_4bit=True,
    bnb_4bit_quant_type="nf4",
    bnb_4bit_compute_dtype=torch.bfloat16,
    bnb_4bit_use_double_quant=True
)

# Reset thống kê VRAM.
torch.cuda.reset_peak_memory_stats()

# Load tokenizer.
tokenizer = AutoTokenizer.from_pretrained(
    MODEL,
    local_files_only=True
)

# Load Base Model vào GPU.
print("Loading Base Model...", flush=True)

model = AutoModelForCausalLM.from_pretrained(
    MODEL,
    quantization_config=quantization,
    device_map={"": 0},
    torch_dtype=torch.bfloat16,
    local_files_only=True,
    trust_remote_code=False
)

model.config.use_cache = False

# Chuẩn bị model cho QLoRA training.
model = prepare_model_for_kbit_training(
    model,
    use_gradient_checkpointing=True
)

# Cấu hình LoRA Adapter.
lora_config = LoraConfig(
    r=cfg["lora_r"],
    lora_alpha=cfg["lora_alpha"],
    lora_dropout=cfg["lora_dropout"],
    target_modules=cfg["target_modules"],
    bias=cfg["lora_bias"],
    task_type="CAUSAL_LM"
)

# Gắn Adapter vào Base Model.
model = get_peft_model(model, lora_config)
model.train()

print("LORA INITIALIZATION: PASS")
model.print_trainable_parameters()

# Chỉ lấy các trọng số được phép huấn luyện.
trainable = [
    (name, p)
    for name, p in model.named_parameters()
    if p.requires_grad
]

assert trainable
assert all("lora_" in name for name, p in trainable)

# Lưu bản sao trọng số trước khi cập nhật.
before = {
    name: p.detach().cpu().clone()
    for name, p in trainable
}

# Khởi tạo optimizer.
optimizer = bnb.optim.PagedAdamW8bit(
    [p for name, p in trainable],
    lr=cfg["learning_rate"],
    weight_decay=cfg["weight_decay"]
)

# Đọc Training Dataset.
records = [
    json.loads(line)
    for line in DATA.read_text(
        encoding="utf-8-sig"
    ).splitlines()
    if line.strip()
]

assert len(records) == 100

# Chọn 4 mẫu dài nhất để thử tải bộ nhớ.
steps = cfg["gradient_accumulation_steps"]

records = sorted(
    records,
    key=lambda r: r["token_count"],
    reverse=True
)[:steps]

optimizer.zero_grad(set_to_none=True)

losses = []
start = time.perf_counter()

# Thử một chu kỳ gradient accumulation.
for index, record in enumerate(records, 1):

    # Tạo prompt chỉ chứa System và User.
    prompt = tokenizer.apply_chat_template(
        record["messages"][:-1],
        tokenize=False,
        add_generation_prompt=True
    )

    # Tạo hội thoại đầy đủ có câu trả lời.
    full = tokenizer.apply_chat_template(
        record["messages"],
        tokenize=False,
        add_generation_prompt=False
    )

    # Tokenize prompt.
    prompt_ids = tokenizer(
        prompt,
        add_special_tokens=False
    )["input_ids"]

    # Tokenize hội thoại đầy đủ.
    full_ids = tokenizer(
        full,
        add_special_tokens=False
    )["input_ids"]

    # Kiểm tra ranh giới token của prompt.
    assert full_ids[:len(prompt_ids)] == prompt_ids
    assert len(full_ids) <= cfg["max_seq_length"]
    assert len(full_ids) > len(prompt_ids)

    # Chuyển dữ liệu vào GPU.
    input_ids = torch.tensor(
        [full_ids],
        dtype=torch.long,
        device="cuda"
    )

    attention_mask = torch.ones_like(input_ids)

    # Chỉ tính loss trên câu trả lời Assistant.
    labels = input_ids.clone()
    labels[:, :len(prompt_ids)] = -100

    supervised = int((labels != -100).sum().item())
    assert supervised > 0

    # Forward Pass và Loss Calculation.
    with torch.autocast(
        device_type="cuda",
        dtype=torch.bfloat16
    ):
        output = model(
            input_ids=input_ids,
            attention_mask=attention_mask,
            labels=labels
        )

        loss = output.loss

    # Kiểm tra loss hợp lệ.
    assert torch.isfinite(loss).item()

    losses.append(loss.item())

    # Backward Pass và tích lũy gradient.
    (loss / steps).backward()

    print(f"\nMICRO STEP {index}/{steps}")
    print("Case:", record["case_id"])
    print("Total tokens:", len(full_ids))
    print("Supervised tokens:", supervised)
    print("Loss:", round(loss.item(), 6))
    print("FORWARD/BACKWARD: PASS", flush=True)

    # Giải phóng tensor không còn cần thiết.
    del output, loss, input_ids, labels, attention_mask

# Kiểm tra gradient và giới hạn gradient norm.
grad_norm = torch.nn.utils.clip_grad_norm_(
    [p for name, p in trainable],
    cfg["max_grad_norm"]
)

assert torch.isfinite(grad_norm).item()
assert grad_norm.item() > 0

# Cập nhật trọng số LoRA.
optimizer.step()
optimizer.zero_grad(set_to_none=True)

torch.cuda.synchronize()

# Xác minh trọng số đã thay đổi.
changed = 0

for name, p in trainable:

    current = p.detach().cpu()

    assert torch.isfinite(current).all().item()

    if not torch.equal(before[name], current):
        changed += 1

assert changed > 0

# Báo cáo kết quả.
print("\n===== FINAL STATUS =====")
print("Base Model: PASS")
print("LoRA Adapter: PASS")
print("Assistant Loss Masking: PASS")
print("Forward Pass: PASS")
print("Backward Pass: PASS")
print("Optimizer Step: PASS")
print("Changed LoRA tensors:", changed)
print("Gradient norm:", round(grad_norm.item(), 6))
print("Average loss:", round(sum(losses) / len(losses), 6))
print("Peak allocated VRAM GiB:", round(
    torch.cuda.max_memory_allocated() / 1024**3, 2
))
print("Peak reserved VRAM GiB:", round(
    torch.cuda.max_memory_reserved() / 1024**3, 2
))
print("Elapsed seconds:", round(
    time.perf_counter() - start, 2
))
print("Optimizer steps completed: 1")
print("Smoke test adapter saved: NO")
print("Full training performed: NO")
print("STAGE 7.6.3 SMOKE TEST: PASS")
