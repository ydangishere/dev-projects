
import os, json, sqlite3, urllib.request, traceback, threading
from pathlib import Path

import numpy as np
import torch
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from transformers import AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig
from peft import PeftModel

CFG = json.loads(
    Path(os.environ["DXA_CONFIG"]).read_text(encoding="utf-8")
)

INDEX = Path(CFG["index"])
ADAPTER = CFG["adapter"]
BASE = CFG["base"]
MODEL = CFG["embedding_model"]
THRESHOLD = CFG["threshold"]

app = FastAPI(
    title="DXA-FT Hybrid API",
    description="QLoRA V6 + BGE-M3 Semantic Retrieval",
    version="2.0.0"
)

state = {"ready": False}
generation_lock = threading.Lock()

class QuestionRequest(BaseModel):
    question: str = Field(min_length=2, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=20)

def embed(question):
    # Force BGE-M3 onto CPU to reserve GPU for QLoRA.
    payload = json.dumps({
        "model": MODEL,
        "input": [question],
        "truncate": True,
        "keep_alive": "5m",
        "options": {"num_gpu": 0}
    }).encode()

    req = urllib.request.Request(
        "http://127.0.0.1:11434/api/embed",
        data=payload,
        headers={"Content-Type": "application/json"}
    )

    with urllib.request.urlopen(req, timeout=240) as r:
        result = json.loads(r.read())

    q = np.asarray(result["embeddings"][0], dtype=np.float32)

    if q.shape[0] != state["vectors"].shape[1]:
        raise RuntimeError("Embedding dimension mismatch.")

    norm = np.linalg.norm(q)
    if norm == 0:
        raise RuntimeError("Invalid zero embedding.")

    return q / norm

def get_meta(obj, names):
    if isinstance(obj, dict):
        for k, v in obj.items():
            key = str(k).lower().replace("_", "")
            if key in names and isinstance(v, (str, int, float)):
                return v

        for v in obj.values():
            value = get_meta(v, names)
            if value is not None:
                return value

    elif isinstance(obj, list):
        for v in obj:
            value = get_meta(v, names)
            if value is not None:
                return value

    return None

def retrieve(question, top_k):
    q = embed(question)
    scores = state["vectors"] @ q

    k = min(top_k, len(scores))
    ids = np.argpartition(scores, -k)[-k:]
    ids = ids[np.argsort(scores[ids])[::-1]]

    conn = sqlite3.connect(INDEX / "chunks.sqlite")
    results = []

    for idx in ids:
        row = conn.execute(
            "SELECT chunk_id, text, payload FROM chunks WHERE row_id=?",
            (int(idx),)
        ).fetchone()

        if row is None:
            continue

        payload = json.loads(row[2])

        results.append({
            "chunk_id": row[0],
            "score": float(scores[idx]),
            "text": row[1],
            "source_id": get_meta(payload, {"sourceid"}),
            "video_id": get_meta(payload, {"videoid"}),
            "url": get_meta(payload, {"url", "sourceurl"}),
            "timestamp": get_meta(payload, {"timestamp", "starttime"})
        })

    conn.close()
    return results

@app.on_event("startup")
def startup():
    state["vectors"] = np.load(
        INDEX / "vectors.npy", mmap_mode="r"
    )

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA unavailable.")

    torch.set_num_threads(4)
    torch.cuda.empty_cache()

    state["gpu_before_load"] = torch.cuda.mem_get_info()[0]

    quant = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_use_double_quant=True,
        bnb_4bit_compute_dtype=torch.float16
    )

    tokenizer_path = ADAPTER
    if not (Path(ADAPTER) / "tokenizer_config.json").is_file():
        tokenizer_path = BASE

    tokenizer = AutoTokenizer.from_pretrained(
        tokenizer_path, local_files_only=True
    )

    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token

    base = AutoModelForCausalLM.from_pretrained(
        BASE,
        local_files_only=True,
        quantization_config=quant,
        torch_dtype=torch.float16,
        device_map="auto",
        low_cpu_mem_usage=True
    )

    model = PeftModel.from_pretrained(
        base, ADAPTER, is_trainable=False
    )
    model.eval()

    state["tokenizer"] = tokenizer
    state["model"] = model
    state["ready"] = True

    free, total = torch.cuda.mem_get_info()
    print(
        f"MODEL READY | GPU total={total/1024**3:.2f}GB "
        f"| free={free/1024**3:.2f}GB",
        flush=True
    )

@app.get("/health")
def health():
    return {"status": "alive", "service": "DXA-FT Hybrid"}

@app.get("/ready")
def ready():
    if not state["ready"]:
        raise HTTPException(503, "Model loading")

    return {
        "status": "ready",
        "semantic_chunks": len(state["vectors"]),
        "adapter": ADAPTER
    }

@app.get("/runtime")
def runtime():
    free, total = torch.cuda.mem_get_info()
    return {
        "gpu_total_gb": round(total / 1024**3, 2),
        "gpu_free_gb": round(free / 1024**3, 2),
        "gpu_allocated_gb": round(
            torch.cuda.memory_allocated() / 1024**3, 2
        )
    }

@app.post("/search")
def search(req: QuestionRequest):
    if not state["ready"]:
        raise HTTPException(503, "Not ready")

    try:
        return {
            "question": req.question,
            "results": retrieve(req.question, req.top_k)
        }
    except Exception as e:
        raise HTTPException(500, str(e))

@app.post("/answer")
def answer(req: QuestionRequest):
    if not state["ready"]:
        raise HTTPException(503, "Not ready")

    with generation_lock:
        try:
            # Semantic embedding runs on CPU.
            evidence = retrieve(req.question, req.top_k)

            best = evidence[0]["score"] if evidence else 0.0
            use_semantic = best >= THRESHOLD

            context = ""
            if use_semantic:
                context = "\n\n".join(
                    "[Chunk " + str(x["chunk_id"]) + "]\n" +
                    x["text"][:900]
                    for x in evidence[:2]
                )

            system = (
                "You are DXA, a motorcycle troubleshooting assistant. "
                "Give technically careful diagnostic guidance. "
                "Distinguish confirmed evidence from possible causes. "
                "Never invent technical specifications or repair procedures. "
                "State uncertainty when evidence is insufficient."
            )

            user = req.question
            if use_semantic:
                user += "\n\nRelevant technical evidence:\n" + context

            messages = [
                {"role": "system", "content": system},
                {"role": "user", "content": user}
            ]

            tokenizer = state["tokenizer"]
            model = state["model"]

            prompt = tokenizer.apply_chat_template(
                messages,
                tokenize=False,
                add_generation_prompt=True
            )

            inputs = tokenizer(
                prompt,
                return_tensors="pt",
                truncation=True,
                max_length=768
            )

            device = model.get_input_embeddings().weight.device
            inputs = {k: v.to(device) for k, v in inputs.items()}

            input_length = inputs["input_ids"].shape[1]

            # Keep generation memory low on RTX 3060 8GB.
            torch.cuda.empty_cache()

            with torch.inference_mode():
                output = model.generate(
                    **inputs,
                    max_new_tokens=128,
                    do_sample=False,
                    use_cache=True,
                    repetition_penalty=1.05,
                    pad_token_id=tokenizer.pad_token_id,
                    eos_token_id=tokenizer.eos_token_id
                )

            answer_text = tokenizer.decode(
                output[0][input_length:],
                skip_special_tokens=True
            ).strip()

            if not answer_text:
                raise RuntimeError("Model returned empty answer.")

            free, total = torch.cuda.mem_get_info()

            return {
                "answer": answer_text,
                "route": (
                    "semantic_augmented"
                    if use_semantic else "fine_tune_only"
                ),
                "semantic_used": use_semantic,
                "similarity": round(best, 5),
                "citations": evidence[:2] if use_semantic else [],
                "gpu_free_gb": round(free / 1024**3, 2)
            }

        except torch.cuda.OutOfMemoryError as e:
            torch.cuda.empty_cache()
            raise HTTPException(
                503, "GPU memory exhausted during inference."
            )

        except Exception as e:
            torch.cuda.empty_cache()
            traceback.print_exc()
            raise HTTPException(500, str(e))
