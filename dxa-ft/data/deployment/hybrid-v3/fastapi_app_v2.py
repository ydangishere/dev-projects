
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

state = {"ready": False, "model": None, "model_status": "lazy_not_loaded"}
generation_lock = threading.Lock()

QA_ROUTE_REGISTRY = Path(__file__).with_name("verified_qa_case_ids.json")
QA_ROUTE_DATA = json.loads(QA_ROUTE_REGISTRY.read_text(encoding="utf-8"))
VERIFIED_TRAIN_CASE_IDS = set(QA_ROUTE_DATA["case_ids"])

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
            "route_reason": payload.get("route_reason"),
            "case_id": get_meta(payload, {"caseid"}),
            "qa_validation_status": get_meta(
                payload,
                {"qavalidationstatus", "humanreviewstatus", "reviewstatus", "expertreviewstatus"}
            ),
            "source_file": get_meta(payload, {"sourcefile"}),
            "source_ref": get_meta(payload, {"sourceref"}),
            "source_id": get_meta(payload, {"sourceid"}),
            "video_id": get_meta(payload, {"videoid"}),
            "url": get_meta(payload, {"url", "sourceurl"}),
            "timestamp": get_meta(payload, {"timestamp", "starttime"})
        })

    conn.close()
    return results

def is_verified_qa(item):
    # Route only cases that are both human-verified and present in V6 training.
    # Registry IDs are derived from the intersection of those two source sets.
    case_id = str(item.get("case_id") or "").strip().upper()
    return case_id in VERIFIED_TRAIN_CASE_IDS

def load_model():
    if state["model"] is not None:
        return

    if not torch.cuda.is_available():
        state["model_status"] = "unavailable_cuda_required_for_verified_qa_route"
        raise HTTPException(503, "CUDA is required for the verified-QA generation route.")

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
    state["model_status"] = "loaded_for_verified_qa"

    free, total = torch.cuda.mem_get_info()
    print(
        f"MODEL READY | GPU total={total/1024**3:.2f}GB "
        f"| free={free/1024**3:.2f}GB",
        flush=True
    )

@app.on_event("startup")
def startup():
    state["vectors"] = np.load(
        INDEX / "vectors.npy", mmap_mode="r"
    )
    state["ready"] = True

@app.get("/health")
def health():
    return {"status": "alive", "service": "DXA-FT Hybrid"}

@app.get("/ready")
def ready():
    if not state["ready"]:
        raise HTTPException(503, "Retrieval index is loading")

    return {
        "status": "ready",
        "semantic_chunks": len(state["vectors"]),
        "retrieval_first": True,
        "verified_qa_case_ids": sorted(VERIFIED_TRAIN_CASE_IDS),
        "model_status": state["model_status"],
        "adapter": ADAPTER
    }

@app.get("/runtime")
def runtime():
    if not torch.cuda.is_available():
        return {
            "gpu_available": False,
            "model_loaded": state["model"] is not None,
            "model_status": state["model_status"]
        }

    free, total = torch.cuda.mem_get_info()
    return {
        "gpu_available": True,
        "gpu_total_gb": round(total / 1024**3, 2),
        "gpu_free_gb": round(free / 1024**3, 2),
        "gpu_allocated_gb": round(
            torch.cuda.memory_allocated() / 1024**3, 2
        ),
        "model_loaded": state["model"] is not None,
        "model_status": state["model_status"]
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

    try:
        # Retrieval runs first. Only review-verified cases included in V6 training
        # may reach QLoRA; all other relevant content stays on the retrieval route.
        evidence = retrieve(req.question, req.top_k)
        best = evidence[0]["score"] if evidence else 0.0
        eligible = [x for x in evidence if x["score"] >= THRESHOLD]

        if not eligible:
            return {
                "answer": "No sufficiently relevant source chunk was found. Please add more context or rephrase the question.",
                "route": "abstain_no_relevant_chunk",
                "semantic_used": False,
                "model_used": False,
                "similarity": round(best, 5),
                "citations": []
            }

        verified = [x for x in eligible if is_verified_qa(x)]

        if not verified:
            excerpts = eligible[:3]
            answer_text = (
                "Retrieved source excerpts (QA validation is not confirmed):\n\n" +
                "\n\n---\n\n".join(x["text"][:1800] for x in excerpts)
            )
            return {
                "answer": answer_text,
                "route": "retrieval_unverified_or_not_in_v6_train",
                "semantic_used": True,
                "model_used": False,
                "qa_validation_status": "not_eligible_for_finetuning",
                "similarity": round(best, 5),
                "citations": excerpts
            }

        # Load the adapter only when a retrieved case is in the validated/trainable registry.
        with generation_lock:
            load_model()
            context = "\n\n".join(
                "[Verified QA chunk " + str(x["chunk_id"]) + "]\n" +
                x["text"][:900]
                for x in verified[:2]
            )
            system = (
                "You are DXA, a motorcycle troubleshooting assistant. "
                "Answer only from the explicitly verified QA evidence provided. "
                "Do not add unverified technical specifications or repair steps. "
                "If the evidence does not answer the question, state that clearly."
            )
            user = req.question + "\n\nVerified QA evidence:\n" + context
            messages = [
                {"role": "system", "content": system},
                {"role": "user", "content": user}
            ]
            tokenizer = state["tokenizer"]
            model = state["model"]
            prompt = tokenizer.apply_chat_template(
                messages, tokenize=False, add_generation_prompt=True
            )
            inputs = tokenizer(
                prompt, return_tensors="pt", truncation=True, max_length=768
            )
            device = model.get_input_embeddings().weight.device
            inputs = {k: v.to(device) for k, v in inputs.items()}
            input_length = inputs["input_ids"].shape[1]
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
                output[0][input_length:], skip_special_tokens=True
            ).strip()
            if not answer_text:
                raise RuntimeError("Model returned empty answer.")
            free, _ = torch.cuda.mem_get_info()
            return {
                "answer": answer_text,
                "route": "verified_qa_finetuned",
                "semantic_used": True,
                "model_used": True,
                "qa_validation_status": "verified",
                "similarity": round(best, 5),
                "citations": verified[:2],
                "gpu_free_gb": round(free / 1024**3, 2)
            }

    except torch.cuda.OutOfMemoryError:
        torch.cuda.empty_cache()
        raise HTTPException(503, "GPU memory exhausted during verified-QA inference.")
    except HTTPException:
        raise
    except Exception as e:
        if state["model"] is not None:
            torch.cuda.empty_cache()
        traceback.print_exc()
        raise HTTPException(500, str(e))
