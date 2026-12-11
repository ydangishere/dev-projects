import sys, os, json, time, hashlib, sqlite3, subprocess
import urllib.request, urllib.error, shutil, traceback
from pathlib import Path

ROOT, SOURCE, OUT = map(Path, sys.argv[1:4])

MODEL = "bge-m3"
BATCH = 32
API = "http://127.0.0.1:11434"

REPORT = OUT / "FINAL_EXECUTION_REPORT.txt"
DB = OUT / "chunks.sqlite"
VECTORS = OUT / "vectors.npy"
STATE = OUT / "embedding_state.json"

status = "BLOCKED"
error = ""
metrics = {}
started = time.time()

def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda: f.read(1024*1024), b""):
            h.update(b)
    return h.hexdigest()

def atomic_json(path, obj):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(
        json.dumps(obj, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )
    os.replace(tmp, path)

def api(path, body=None, timeout=600):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(
        API + path,
        data=data,
        headers={"Content-Type": "application/json"},
        method="GET" if body is None else "POST"
    )
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))

def norm_key(k):
    return "".join(c.lower() for c in str(k) if c.isalnum())

PRIORITY = {
    "chunktext": 0,
    "semantictext": 1,
    "text": 2,
    "pagecontent": 3,
    "content": 4,
    "passage": 5,
    "transcript": 6,
    "transcripttext": 7,
    "knowledgetext": 8,
    "knowledge": 9,
    "description": 10,
    "body": 11,
    "answer": 12,
    "fix": 13,
    "procedure": 14,
    "steps": 15,
    "symptom": 16,
    "cause": 17,
    "segment": 18,
    "paragraph": 19,
    "title": 20
}

def extract_text(record):
    candidates = []

    def walk(obj):
        if isinstance(obj, dict):
            for key, value in obj.items():
                nk = norm_key(key)

                if isinstance(value, str) and nk in PRIORITY:
                    value = value.strip()
                    if len(value) >= 10:
                        candidates.append(
                            (PRIORITY[nk], -len(value), value)
                        )
                elif isinstance(value, (dict, list)):
                    walk(value)

        elif isinstance(obj, list):
            for value in obj:
                walk(value)

    walk(record)

    if candidates:
        candidates.sort()
        return candidates[0][2]

    # Fallback: preserve substantive text from an unknown schema.
    strings = []

    def fallback(obj):
        if isinstance(obj, dict):
            for k, v in obj.items():
                if norm_key(k) in {
                    "id", "videoid", "sourceid", "url",
                    "timestamp", "metadata", "provenance"
                }:
                    continue
                fallback(v)
        elif isinstance(obj, list):
            for v in obj:
                fallback(v)
        elif isinstance(obj, str) and len(obj.strip()) >= 30:
            strings.append(obj.strip())

    fallback(record)

    if strings:
        return max(strings, key=len)

    return None

def find_ollama():
    exe = shutil.which("ollama")

    if exe:
        return exe

    locations = [
        Path(os.environ.get("LOCALAPPDATA", "")) /
            "Programs/Ollama/ollama.exe",
        Path("C:/Program Files/Ollama/ollama.exe")
    ]

    for p in locations:
        if p.is_file():
            return str(p)

    raise RuntimeError("Ollama CLI not installed.")

def ensure_ollama():
    exe = find_ollama()

    try:
        api("/api/tags", timeout=5)
    except Exception:
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)

        subprocess.Popen(
            [exe, "serve"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=flags
        )

        ready = False

        for _ in range(60):
            time.sleep(2)
            try:
                api("/api/tags", timeout=5)
                ready = True
                break
            except Exception:
                pass

        if not ready:
            raise RuntimeError("Ollama service failed to start.")

    tags = api("/api/tags")
    names = [
        x.get("name", "").split(":")[0]
        for x in tags.get("models", [])
    ]

    if MODEL not in names:
        print("Downloading local BGE-M3 model...", flush=True)
        subprocess.run(
            [exe, "pull", MODEL],
            check=True
        )

    metrics["Ollama"] = "PASS"
    metrics["Embedding model"] = MODEL
    return exe

def embed(texts):
    result = api(
        "/api/embed",
        {
            "model": MODEL,
            "input": texts,
            "truncate": True
        }
    )

    vectors = result.get("embeddings")

    if not isinstance(vectors, list) or len(vectors) != len(texts):
        raise RuntimeError("Invalid embedding response.")

    import numpy as np

    arr = np.asarray(vectors, dtype=np.float32)

    if arr.ndim != 2 or not np.isfinite(arr).all():
        raise RuntimeError("Invalid embedding dimensions or values.")

    norms = np.linalg.norm(arr, axis=1, keepdims=True)

    if np.any(norms == 0):
        raise RuntimeError("Zero-length embedding detected.")

    return arr / norms

def build_search_script():
    code = r'''
import sys, json, sqlite3, urllib.request
from pathlib import Path
import numpy as np

BASE = Path(__file__).parent
CONFIG = json.loads((BASE / "config.json").read_text())
MODEL = CONFIG["model"]

def embed_query(question):
    body = json.dumps({
        "model": MODEL,
        "input": [question]
    }).encode()

    req = urllib.request.Request(
        "http://127.0.0.1:11434/api/embed",
        data=body,
        headers={"Content-Type": "application/json"}
    )

    with urllib.request.urlopen(req, timeout=120) as r:
        data = json.loads(r.read())

    q = np.asarray(data["embeddings"][0], dtype=np.float32)
    q /= np.linalg.norm(q)
    return q

def search(question, top_k=5):
    vectors = np.load(BASE / "vectors.npy", mmap_mode="r")
    q = embed_query(question)

    scores = vectors @ q
    ids = np.argpartition(scores, -top_k)[-top_k:]
    ids = ids[np.argsort(scores[ids])[::-1]]

    db = sqlite3.connect(BASE / "chunks.sqlite")
    output = []

    for idx in ids:
        row = db.execute(
            "SELECT chunk_id, text, payload FROM chunks WHERE row_id=?",
            (int(idx),)
        ).fetchone()

        if row:
            output.append({
                "row_id": int(idx),
                "chunk_id": row[0],
                "score": float(scores[idx]),
                "text": row[1],
                "source_record": json.loads(row[2])
            })

    db.close()
    return output

if __name__ == "__main__":
    question = " ".join(sys.argv[1:])
    if not question:
        raise SystemExit("Usage: python semantic_search.py <question>")

    print(json.dumps(
        search(question),
        ensure_ascii=False,
        indent=2
    ))
'''
    (OUT / "semantic_search.py").write_text(code, encoding="utf-8")

try:
    import numpy as np

    # STEP 7: OWNER ACCEPTANCE, SKIP EVALUATION.
    metrics["Step 7"] = "SKIPPED_BY_OWNER"
    metrics["Step 7 workflow acceptance"] = "ACCEPTED"
    metrics["Model quality evaluation"] = "NOT PERFORMED"
    metrics["Production quality approval"] = "NOT CLAIMED"

    source_hash = sha256(SOURCE)
    metrics["Semantic input"] = str(SOURCE)
    metrics["Input SHA256"] = source_hash

    # 1. Build metadata database without dropping records.
    if DB.exists():
        manifest_path = OUT / "source_manifest.json"

        if not manifest_path.is_file():
            raise RuntimeError("Existing database lacks source manifest.")

        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

        if manifest["sha256"] != source_hash:
            raise RuntimeError("Existing index belongs to another source.")

        conn = sqlite3.connect(DB)
        count = conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]

    else:
        temp_db = OUT / "chunks.building.sqlite"

        if temp_db.exists():
            temp_db.unlink()

        conn = sqlite3.connect(temp_db)

        conn.execute("""
            CREATE TABLE chunks (
                row_id INTEGER PRIMARY KEY,
                chunk_id TEXT,
                text TEXT NOT NULL,
                payload TEXT NOT NULL
            )
        """)

        conn.execute("CREATE INDEX idx_chunk_id ON chunks(chunk_id)")

        count = 0
        missing = 0
        batch_rows = []

        with SOURCE.open("r", encoding="utf-8-sig") as f:
            for line_no, line in enumerate(f, 1):
                if not line.strip():
                    continue

                record = json.loads(line)
                text = extract_text(record)

                if not text:
                    missing += 1
                    raise RuntimeError(
                        f"Semantic record {line_no} has no usable text."
                    )

                chunk_id = (
                    record.get("chunk_id")
                    or record.get("id")
                    or record.get("record_id")
                    or str(line_no)
                ) if isinstance(record, dict) else str(line_no)

                batch_rows.append((
                    count,
                    str(chunk_id),
                    text,
                    json.dumps(record, ensure_ascii=False)
                ))

                count += 1

                if len(batch_rows) >= 1000:
                    conn.executemany(
                        "INSERT INTO chunks VALUES (?,?,?,?)",
                        batch_rows
                    )
                    conn.commit()
                    batch_rows.clear()

        if batch_rows:
            conn.executemany(
                "INSERT INTO chunks VALUES (?,?,?,?)",
                batch_rows
            )
            conn.commit()

        conn.close()
        os.replace(temp_db, DB)

        conn = sqlite3.connect(DB)

        atomic_json(
            OUT / "source_manifest.json",
            {
                "source": str(SOURCE),
                "sha256": source_hash,
                "records": count
            }
        )

    metrics["Semantic records"] = count

    if count == 0:
        raise RuntimeError("No semantic records found.")

    # 2. Start local embedding engine.
    ensure_ollama()

    # 3. Resume or initialize vector embeddings.
    if STATE.exists():
        state = json.loads(STATE.read_text(encoding="utf-8"))

        if (
            state["source_sha256"] != source_hash
            or state["records"] != count
            or state["model"] != MODEL
        ):
            raise RuntimeError("Embedding resume state mismatch.")

        completed = int(state["completed"])
        dimension = int(state["dimension"])

        vectors = np.load(VECTORS, mmap_mode="r+")

        if vectors.shape != (count, dimension):
            raise RuntimeError("Vector matrix shape mismatch.")

    else:
        completed = 0

        first = conn.execute(
            "SELECT text FROM chunks ORDER BY row_id LIMIT ?",
            (BATCH,)
        ).fetchall()

        first_vectors = embed([x[0] for x in first])
        dimension = first_vectors.shape[1]

        vectors = np.lib.format.open_memmap(
            VECTORS,
            mode="w+",
            dtype=np.float32,
            shape=(count, dimension)
        )

        vectors[:len(first)] = first_vectors
        vectors.flush()

        completed = len(first)

        atomic_json(STATE, {
            "model": MODEL,
            "source_sha256": source_hash,
            "records": count,
            "dimension": dimension,
            "completed": completed
        })

    metrics["Embedding dimensions"] = dimension

    # 4. Generate all remaining embeddings with resumable checkpoints.
    while completed < count:
        rows = conn.execute(
            "SELECT text FROM chunks WHERE row_id >= ? ORDER BY row_id LIMIT ?",
            (completed, BATCH)
        ).fetchall()

        if not rows:
            raise RuntimeError("Unexpected end of semantic records.")

        batch_vectors = embed([r[0] for r in rows])

        if batch_vectors.shape[1] != dimension:
            raise RuntimeError("Embedding dimension changed.")

        end = completed + len(rows)

        vectors[completed:end] = batch_vectors
        vectors.flush()

        completed = end

        atomic_json(STATE, {
            "model": MODEL,
            "source_sha256": source_hash,
            "records": count,
            "dimension": dimension,
            "completed": completed
        })

        if completed % 1024 == 0 or completed == count:
            print(
                f"Embedded: {completed}/{count} "
                f"({completed/count*100:.1f}%)",
                flush=True
            )

    metrics["Embedding rows"] = completed
    metrics["Embedding completion"] = "100%"

    # 5. Check integrity.
    if not np.isfinite(vectors).all():
        raise RuntimeError("Non-finite vectors detected.")

    metrics["Vector integrity"] = "PASS"
    metrics["Metadata rows"] = conn.execute(
        "SELECT COUNT(*) FROM chunks"
    ).fetchone()[0]

    # 6. Save vector index configuration.
    config = {
        "model": MODEL,
        "dimensions": dimension,
        "records": count,
        "metric": "cosine_similarity",
        "normalization": "L2",
        "index_type": "NumPy Flat Vector Index",
        "vector_file": "vectors.npy",
        "metadata_database": "chunks.sqlite"
    }

    atomic_json(OUT / "config.json", config)
    build_search_script()

    # 7. Smoke-test vector retrieval, not semantic correctness.
    smoke_queries = [
        "Xe máy không khởi động được, nguyên nhân và cách xử lý.",
        "Xe máy bị trượt phanh sau khi đi mưa.",
        "Động cơ xe máy bị nóng bất thường khi vận hành."
    ]

    smoke = []

    for question in smoke_queries:
        q = embed([question])[0]
        scores = vectors @ q
        top = np.argsort(scores)[-5:][::-1]

        smoke.append({
            "question": question,
            "results": len(top),
            "top_scores": [round(float(scores[i]), 5) for i in top]
        })

    atomic_json(OUT / "retrieval_smoke_tests.json", smoke)

    if any(x["results"] != 5 for x in smoke):
        raise RuntimeError("Vector retrieval smoke test failed.")

    metrics["Retrieval smoke tests"] = "3/3 PASS"
    metrics["Vector index"] = "PASS"

    conn.close()

    if sha256(SOURCE) != source_hash:
        raise RuntimeError("Original semantic source changed.")

    metrics["Original semantic source unchanged"] = "PASS"
    metrics["Retention"] = "100%"
    metrics["Vector file size MB"] = round(
        VECTORS.stat().st_size / 1024**2, 2
    )

    status = "PASS - STEP 8 SEMANTIC EMBEDDING AND VECTOR INDEX"

    # 8. Update project state.
    state_file = ROOT / "agent" / "PROJECT_STATE.md"

    if state_file.is_file():
        old = state_file.read_text(encoding="utf-8")

        marker = "## Step 8 Semantic Embedding and Vector Index"

        if marker not in old:
            with state_file.open("a", encoding="utf-8") as f:
                f.write(
                    "\n\n" + marker + "\n"
                    "- Step 7 evaluation: skipped by owner; accepted.\n"
                    "- Local embedding model: Ollama BGE-M3.\n"
                    f"- Semantic records: {count}.\n"
                    f"- Embedding dimensions: {dimension}.\n"
                    "- Vector retrieval smoke tests: 3/3 PASS.\n"
                    f"- Output: {OUT}\n"
                )

except Exception as exc:
    error = repr(exc)
    traceback.print_exc()

finally:
    metrics["Duration minutes"] = round(
        (time.time() - started) / 60, 2
    )

    lines = [
        "========== FINAL EXECUTION REPORT ==========",
        "Project: DXA-FT",
        "Step 7: SKIPPED_BY_OWNER / ACCEPTED",
        "Step 8: " + status,
        "Error: " + (error or "NONE"),
        ""
    ]

    lines.extend(f"{k}: {v}" for k, v in metrics.items())

    lines.extend([
        "",
        "TRAINING: NOT RUN",
        "QA dataset: NOT MODIFIED",
        "Original semantic source: PRESERVED",
        "Paid APIs: NOT USED",
        "Model quality evaluation: SKIPPED BY OWNER",
        "Production approval: NOT CLAIMED",
        "Git commit/push: NOT RUN",
        "",
        "OUTPUT: " + str(OUT),
        "Search script: " + str(OUT / "semantic_search.py"),
        "========== END REPORT =========="
    ])

    REPORT.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))

sys.exit(0 if status.startswith("PASS") else 1)