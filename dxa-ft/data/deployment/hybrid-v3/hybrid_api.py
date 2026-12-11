
import os, json, sqlite3, urllib.request
from pathlib import Path
import numpy as np
import torch
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from transformers import AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig
from peft import PeftModel

CFG = json.loads(Path(os.environ["DXA_HYBRID_CONFIG"]).read_text(encoding="utf-8"))
INDEX = Path(CFG["index"])
ADAPTER = CFG["adapter"]
BASE = CFG["base_model"]
THRESHOLD = float(CFG["threshold"])
OLLAMA = "http://127.0.0.1:11434"
MODEL = CFG["embedding_model"]

app = FastAPI(title="DXA-FT Hybrid Inference", version="1.0.0")
state = {"ready": False}

class SearchRequest(BaseModel):
    question: str = Field(min_length=2, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=20)

class AnswerRequest(BaseModel):
    question: str = Field(min_length=2, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=20)

def query_embedding(question):
    body = json.dumps({
        "model": MODEL,
        "input": [question],
        "truncate": True,
        "keep_alive": "0"
    }).encode()

    req = urllib.request.Request(
        OLLAMA + "/api/embed",
        data=body,
        headers={"Content-Type": "application/json"}
    )

    with urllib.request.urlopen(req, timeout=180) as r:
        data = json.loads(r.read())

    q = np.asarray(data["embeddings"][0], dtype=np.float32)
    q /= np.linalg.norm(q)
    return q

def retrieve(question, top_k):
    q = query_embedding(question)
    vectors = state["vectors"]

    if q.shape[0] != vectors.shape[1]:
        raise RuntimeError("Query embedding dimension mismatch.")

    scores = vectors @ q
    k = min(top_k, len(scores))
    ids = np.argpartition(scores, -k)[-k:]
    ids = ids[np.argsort(scores[ids])[::-1]]

    db = sqlite3.connect(CFG["database"])
    output = []

    for idx in ids:
        row = db.execute(
            "SELECT chunk_id, text, payload FROM chunks WHERE row_id=?",
            (int(idx),)
        ).fetchone()

        if row:
            payload = json.loads(row[2])
            output.append({
                "chunk_id": row[0],
                "score": float(scores[idx]),
                "text": row[1],
                "source_id": get_meta(payload, ["source_id", "sourceid"]),
                "video_id": get_meta(payload, ["video_id", "videoid"]),
                "url": get_meta(payload, ["url", "source_url"]),
                "timestamp": get_meta(payload, ["timestamp", "start_time"])
            })

    db.close()
    return output

def get_meta(obj, names):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if str(k).lower().replace("_", "") in [
                x.replace("_", "") for x in names
            ]:
                if isinstance(v, (str, int, float)):
                    return v
        for v in obj.values():
            result = get_meta(v, names)
            if result is not None:
                return result
    elif isinstance(obj, list):
        for v in obj:
            result = get_meta(v, names)
            if result is not None:
                return result
    return None

@app.on_event("startup")
def load_model():
    state["vectors"] = np.load(INDEX / "vectors.npy", mmap_mode="r")

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA unavailable for V6 inference.")

    dtype = torch.float16

    quant = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_use_double_quant=True,
        bnb_4bit_compute_dtype=dtype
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
        torch_dtype=dtype,
        device_map="auto"
    )

    model = PeftModel.from_pretrained(
        base, ADAPTER, is_trainable=False
    )
    model.eval()

    state["tokenizer"] = tokenizer
    state["model"] = model
    state["ready"] = True

@app.get("/health")
def health():
    return {"status": "alive", "service": "dxa-ft-hybrid"}

@app.get("/ready")
def ready():
    if not state["ready"]:
        raise HTTPException(503, "Model not ready")
    return {"status": "ready", "adapter": ADAPTER, "semantic_index": str(INDEX)}

@app.post("/search")
def search(req: SearchRequest):
    if not state["ready"]:
        raise HTTPException(503, "Service not ready")
    try:
        return {
            "question": req.question,
            "results": retrieve(req.question, req.top_k)
        }
    except Exception as e:
        raise HTTPException(500, str(e))

@app.post("/answer")
def answer(req: AnswerRequest):
    if not state["ready"]:
        raise HTTPException(503, "Service not ready")

    try:
        evidence = retrieve(req.question, req.top_k)
        best_score = evidence[0]["score"] if evidence else 0.0

        # Tu dong dua semantic evidence vao model neu do lien quan dat nguong.
        use_semantic = best_score >= THRESHOLD

        context = ""
        if use_semantic:
            parts = []
            for item in evidence[:3]:
                parts.append(
                    "[Chunk: " + str(item["chunk_id"]) +
                    " | Score: " + str(round(item["score"], 4)) +
                    "]\n" + item["text"][:2500]
                )
            context = "\n\n".join(parts)

        system = (
            "You are DXA motorcycle troubleshooting assistant. "
            "Provide technically careful diagnostic guidance. "
            "Do not invent measurements, causes, or repair procedures. "
            "If evidence is insufficient, clearly state uncertainty."
        )

        user = req.question
        if use_semantic:
            user += "\n\nRelevant technical knowledge:\n" + context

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
            prompt, return_tensors="pt",
            truncation=True, max_length=1536
        )

        device = model.get_input_embeddings().weight.device
        inputs = {k: v.to(device) for k, v in inputs.items()}
        input_len = inputs["input_ids"].shape[1]

        with torch.inference_mode():
            output = model.generate(
                **inputs,
                max_new_tokens=256,
                do_sample=False,
                repetition_penalty=1.05,
                pad_token_id=tokenizer.pad_token_id,
                eos_token_id=tokenizer.eos_token_id
            )

        answer_text = tokenizer.decode(
            output[0][input_len:], skip_special_tokens=True
        ).strip()

        return {
            "answer": answer_text,
            "route": "semantic_augmented" if use_semantic else "fine_tune_only",
            "semantic_used": use_semantic,
            "similarity_threshold": THRESHOLD,
            "top_similarity": round(best_score, 5),
            "citations": evidence[:3] if use_semantic else []
        }

    except Exception as e:
        raise HTTPException(500, str(e))
