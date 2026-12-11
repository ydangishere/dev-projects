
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
