# DXA-FT

DXA-FT is a local Vietnamese motorcycle-troubleshooting system with two answer routes. BGE-M3 retrieves semantic chunks first. A retrieved case is sent to the QLoRA V6 model only when it is both review-verified and represented in the V6 training split. Other relevant knowledge is answered directly from retrieved chunks with provenance; low-relevance searches abstain.

This source release excludes base-model weights, adapter weights, original datasets, and the generated vector index.

## Hybrid Architecture

The diagrams describe the runnable hybrid-v3 service started by `data/deployment/hybrid-v3/START_DXA_FT.cmd`. The service uses a checked-in case registry derived from the intersection of the semantic review release and the V6 training split. The current eligible cases are `C03`, `C06`, and `C09`.

```mermaid
flowchart TB
    Q([User question]) --> API[FastAPI request]
    API --> EMB

    subgraph CPU[Semantic retrieval - CPU]
        direction LR
        EMB[BGE-M3 embedding] --> IDX[(Vector index<br/>+ semantic chunks)] --> SCORE{Relevant chunk<br/>score >= 0.42?}
    end

    SCORE -- No --> ABSTAIN[No relevant chunk<br/>Abstain with source gap]
    SCORE -- Yes --> REGISTRY{Retrieved case is both<br/>review-verified and in V6 train?}

    REGISTRY -- No --> EXCERPT[Return retrieved knowledge<br/>with provenance; no model call]
    REGISTRY -- Yes --> PROMPT[Build grounded prompt<br/>question + verified case evidence]
    Q --> PROMPT

    subgraph GPU[Verified-QA generation - GPU]
        direction LR
        BASE[Qwen2.5-3B-Instruct<br/>4-bit NF4] --> ADAPTER[QLoRA V6 adapter] --> GENERATE[Generate grounded answer]
    end

    PROMPT --> BASE
    EXCERPT --> ANSWER([Answer with route<br/>and source citations])
    GENERATE --> ANSWER
    ABSTAIN --> ANSWER

    classDef entry fill:#E8F1FF,stroke:#3569B8,stroke-width:2px,color:#14243A,font-size:16px;
    classDef cpu fill:#E8F7F2,stroke:#20836B,stroke-width:2px,color:#123D35,font-size:16px;
    classDef decision fill:#FFF4D6,stroke:#C58A16,stroke-width:2px,color:#4D3510,font-size:16px;
    classDef prompt fill:#F0EAFE,stroke:#7651B5,stroke-width:2px,color:#30204D,font-size:16px;
    classDef gpu fill:#FDECEF,stroke:#C24358,stroke-width:2px,color:#4B1E27,font-size:16px;
    class Q,API,ANSWER entry;
    class EMB,IDX,EXCERPT cpu;
    class SCORE,REGISTRY decision;
    class PROMPT,ABSTAIN prompt;
    class BASE,ADAPTER,GENERATE gpu;
    style CPU fill:#F2FBF8,stroke:#20836B,stroke-width:2px
    style GPU fill:#FFF5F6,stroke:#C24358,stroke-width:2px
```

Retrieval always runs first. The API checks each retrieved chunk's `case_id` against `verified_qa_case_ids.json`. That registry contains only case IDs that are both `release_status=verified` and present in the V6 training split. Only those matches can enter QLoRA generation. All other relevant chunks remain retrieval answers with provenance, and low-relevance retrieval abstains. `user_override_pass` is not treated as verified.

## Fine-tuning Pipeline

```mermaid
flowchart LR
    D[Raw DXA DANA sources] --> C[Data curation and provenance checks]
    C --> QA[Reviewed question-answer pairs]
    QA --> S[Training, validation and reserved test split]
    S --> T[Tokenization and assistant-only labels]
    T --> Q[4-bit QLoRA training]
    Q --> V[Validation and checkpointing]
    V --> CP[Checkpoint 76]
    CP --> A[V6 adapter recovery and integrity check]
```

V6 used 310 training pairs and 40 validation pairs. Another 40 test pairs were reserved from training. The accepted adapter was recovered from checkpoint 76 without changing the dataset or rerunning training.

## Fine-tuning Parameters

These values come from the V6 training source, manifest, trainer state, and recovered adapter configuration.

| Parameter | Actual value |
| --- | --- |
| Base model | `Qwen2.5-3B-Instruct` |
| Method | Supervised fine-tuning with QLoRA |
| GPU / VRAM | NVIDIA GeForce RTX 3060 / 8 GB |
| Quantization / dtype | 4-bit NF4 with double quantization / `torch.bfloat16` |
| Configured maximum sequence length | 2,048 tokens |
| Observed maximum / average length | 192 / 121.12 tokens |
| Trainable parameters | 14,966,784 of 3,100,905,472 (0.4827%) |
| LoRA rank / alpha / dropout | 8 / 16 / 0.05 |
| Target modules | `q_proj`, `k_proj`, `v_proj`, `o_proj`, `gate_proj`, `up_proj`, `down_proj` |
| Epochs | 2 configured; 1.96129 completed and owner-accepted against a 1.95 threshold |
| Batch / gradient accumulation | 1 / 8, effective batch 8 |
| Optimizer | `paged_adamw_8bit` |
| Learning rate / scheduler | `1e-4` / cosine |
| Warmup / weight decay / max grad norm | 0.05 / 0.01 / 0.3 |
| Gradient checkpointing / seed | Enabled / 42 |
| Training steps / duration | 76 / 9.32 minutes |
| Training loss | 2.38766 |
| Baseline validation loss | 4.38515 |
| Best accepted validation loss | 3.05071 |

The first validation checkpoint produced the best accepted loss. Checkpoint 76 recorded a later evaluation loss of 3.18720. The adapter passed local integrity and inference execution checks, but lexical evaluation does not establish independent technical correctness or production approval.

## Minimum Runtime Prerequisites

The retrieval route does not require a CUDA GPU. A CUDA GPU is required when a query matches an eligible verified-and-trained case and uses QLoRA generation. These are the recorded working prerequisites, not a claim that every lower specification will work.

```mermaid
flowchart TD
    H[Windows host] --> PS[PowerShell control scripts]
    H --> PY[Python 3.10 environment]
    PY --> PKG[FastAPI, Uvicorn, NumPy, PyTorch and model libraries]
    PKG --> API[FastAPI retrieval service]
    API --> CPU[CPU retrieval path]
    CPU --> O[Ollama with BGE-M3]
    O --> IDX[Vector file + SQLite chunks]
    IDX --> RET[Retrieval-first answers with citations]
    H -.-> GPU[CUDA GPU - 8 GB VRAM for eligible QA route]
    GPU --> FT[Qwen2.5-3B + V6 adapter]
    FT --> GEN[Grounded generation for verified QA]
    RET --> READY[Runtime ready]
    GEN --> READY
```

### Hardware

- CPU and system memory sufficient to run Ollama/BGE-M3 and memory-map the local vector file while reading SQLite chunks. Retrieval-first does not require a discrete GPU.
- Verified-and-trained QA route: NVIDIA CUDA-capable GPU with 8 GB VRAM. The recorded RTX 3060 runtime reported about 4.64 GB free after inference. Retrieval-only queries do not load the model.
- Local storage for BGE-M3 and the retrieval index. The recorded deployment also used an approximately 5.9 GB Qwen base model, a 672 MB vector file, a multi-gigabyte SQLite chunk database, and a roughly 60 MB adapter.

### Software

- Windows, PowerShell, Python 3.10.11, and an NVIDIA driver.
- PyTorch 2.4.0, Transformers 4.46.3, PEFT 0.21.3, FastAPI 0.162.5, Uvicorn 0.54.0, NumPy 1.26.4, and Pydantic 2.14.4. CUDA 12.4 and bitsandbytes 0.45.5 are needed only for the optional QLoRA generation route.
- Ollama 0.40.21 with `bge-m3` installed locally.

### Local assets by route

| Asset | Role |
| --- | --- |
| Ollama `bge-m3` model | Required: CPU query embeddings |
| `models/Qwen2.5-3B-Instruct/` | Required for eligible verified-and-trained QA generation |
| `outputs/dxa-ft-v6-20261209-110559/adapter_owner_accepted_20261209-114446/` | Required for eligible verified-and-trained QA generation |
| `data/deployment/hybrid-v3/verified_qa_case_ids.json` | Runtime allowlist derived from verified review status and V6 train membership |
| `data/semantic/hybrid_bge_m3_v1/vectors.npy` | Normalized 1024-dimensional vectors |
| `data/semantic/hybrid_bge_m3_v1/chunks.sqlite` | Semantic chunks and metadata |

## Deployment Architecture

```mermaid
flowchart TB
    B([Browser]) -->|HTTP · 8021| UI[Frontend and local proxy]
    UI -->|Search and answer requests| API[FastAPI behind Uvicorn · 8011]

    subgraph CPU[Retrieval services · CPU]
        direction LR
        O[Ollama<br/>BGE-M3] -->|Query vector| VI[(NumPy vector index<br/>+ SQLite chunks)]
    end

    API -->|Embed query| O
    VI -->|Ranked chunks + metadata| API
    API --> RELEVANT{Score >= 0.42?}
    RELEVANT -->|No| ABSTAIN[Abstain with source gap]
    RELEVANT -->|Yes| CASE{Case is verified<br/>and included in V6 train?}
    CASE -->|No| EXCERPT[Return retrieved knowledge<br/>and citations; no model call]
    CASE -->|Yes| BASE

    subgraph GPU[Verified-and-trained QA generation · NVIDIA GPU]
        direction LR
        BASE[Qwen2.5-3B-Instruct<br/>4-bit NF4] --> AD[QLoRA V6 adapter] --> GEN[Grounded inference]
    end

    EXCERPT --> API
    ABSTAIN --> API
    GEN --> API
    API --> UI
    UI --> B

    classDef client fill:#E8F1FF,stroke:#3569B8,stroke-width:2px,color:#14243A,font-size:16px;
    classDef service fill:#F0EAFE,stroke:#7651B5,stroke-width:2px,color:#30204D,font-size:16px;
    classDef cpu fill:#E8F7F2,stroke:#20836B,stroke-width:2px,color:#123D35,font-size:16px;
    classDef gpu fill:#FDECEF,stroke:#C24358,stroke-width:2px,color:#4B1E27,font-size:16px;
    class B,UI client;
    class API service;
    class O,VI,EXCERPT,ABSTAIN cpu;
    class RELEVANT,CASE service;
    class BASE,AD,GEN gpu;
    style CPU fill:#F2FBF8,stroke:#20836B,stroke-width:2px
    style GPU fill:#FFF5F6,stroke:#C24358,stroke-width:2px
```

BGE-M3 and the semantic index stay on CPU. FastAPI returns source excerpts for cases outside the verified-and-trained registry without loading or calling QLoRA. The GPU model loads lazily only when retrieved evidence has a `case_id` in that registry; low-relevance retrieval abstains.

## Repository Layout

```text
dxa-ft/
|-- configs/                         # QLoRA configurations
|-- hybrid/                          # CPU retrieval service source
|-- scripts/                         # Data, training and retrieval utilities
|-- tests/                           # Local service tests
|-- outputs/dxa-ft-v6-.../train_v6.py
|                                      # V6 training source and compact metadata
|-- data/semantic/hybrid_bge_m3_v1/ # BGE-M3 build/search source
|-- data/deployment/hybrid-v3/       # FastAPI, Uvicorn control and frontend
|   `-- verified_qa_case_ids.json   # Verified review + V6 train intersection
`-- README.md
```

Virtual environments, models, adapters, datasets, vector files, SQLite indexes, checkpoints, logs, and generated results are ignored.

## How to Run

### 1. Prepare the runtime

Create `.venv-ft`, install the runtime packages, and place the BGE-M3 model and retrieval index at the required paths above. Retrieval answers work without loading Qwen or the adapter. Queries that retrieve `C03`, `C06`, or `C09` can use the verified-and-trained QLoRA route and require CUDA-compatible PyTorch, bitsandbytes, the local Qwen base model, and the V6 adapter. If paths differ, update the JSON files in `data/deployment/hybrid-v3/`.

Start Ollama and install BGE-M3 if necessary:

```powershell
ollama serve
ollama pull bge-m3
```

### 2. Start DXA-FT

From the project directory:

```powershell
.\data\deployment\hybrid-v3\START_DXA_FT.cmd
```

- Frontend: `http://127.0.0.1:8021`
- API: `http://127.0.0.1:8011`
- Swagger UI: `http://127.0.0.1:8011/docs`

### 3. Check status

```powershell
.\data\deployment\hybrid-v3\STATUS_DXA_FT.cmd
```

```powershell
Invoke-RestMethod http://127.0.0.1:8011/health
Invoke-RestMethod http://127.0.0.1:8011/ready
Invoke-RestMethod http://127.0.0.1:8011/runtime
```

Example inference request:

```powershell
$body = @{ question = "Why does the motorcycle engine stall at idle?"; top_k = 5 } | ConvertTo-Json
Invoke-RestMethod -Uri http://127.0.0.1:8011/answer -Method Post -ContentType "application/json" -Body $body
```

### 4. Stop DXA-FT

```powershell
.\data\deployment\hybrid-v3\STOP_DXA_FT.cmd
```

Inference does not require retraining or rebuilding the semantic index. Queries matching `C03`, `C06`, or `C09` use QLoRA V6 with retrieved evidence. Other relevant cases return retrieved excerpts with provenance; low-relevance queries abstain.

## Scope and Limitations

- This is a source release; model weights, adapter weights, original knowledge, and the generated vector index are not included.
- The V6 adapter completed local inference and integrity checks. Independent technical correctness and production readiness are not claimed.
- Retrieval uses local BGE-M3 and a flat NumPy cosine-similarity index over 172,045 semantic chunks.
- The application is configured for loopback access. Authentication, TLS, public hosting, and production capacity planning are outside this release.

