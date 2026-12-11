# DXA-FT

DXA-FT is a local hybrid Vietnamese motorcycle-troubleshooting system. It combines a QLoRA V6 adapter for domain-adapted generation with BGE-M3 semantic retrieval over curated DXA DANA knowledge. Retrieval evidence is added when relevant; otherwise inference uses the fine-tuned path without semantic context.

This source release excludes base-model weights, adapter weights, original datasets, and the generated vector index.

## Hybrid Architecture

The diagrams below describe the runnable hybrid-v3 service started by `data/deployment/hybrid-v3/START_DXA_FT.cmd`.

```mermaid
flowchart TB
    Q([User question]) --> API[FastAPI request]

    subgraph CPU[Semantic retrieval · CPU]
        direction LR
        EMB[BGE-M3 embedding] --> IDX[(Vector index<br/>+ semantic chunks)] --> SCORE{Best retrieval score<br/>≥ 0.42?}
    end

    API --> EMB
    SCORE -- Yes --> EVIDENCE[Retrieved repair evidence]
    SCORE -- No --> NO_EVIDENCE[Continue without retrieved evidence]

    Q --> PROMPT[Build the prompt<br/>question + optional evidence]
    EVIDENCE --> PROMPT
    NO_EVIDENCE --> PROMPT

    subgraph GPU[Fine-tuned generation · GPU]
        direction LR
        BASE[Qwen2.5-3B-Instruct<br/>4-bit NF4] --> ADAPTER[QLoRA V6 adapter] --> GENERATE[Generate answer]
    end

    PROMPT --> BASE
    GENERATE --> ANSWER([Answer with route<br/>and available citations])

    classDef entry fill:#E8F1FF,stroke:#3569B8,stroke-width:2px,color:#14243A,font-size:16px;
    classDef cpu fill:#E8F7F2,stroke:#20836B,stroke-width:2px,color:#123D35,font-size:16px;
    classDef decision fill:#FFF4D6,stroke:#C58A16,stroke-width:2px,color:#4D3510,font-size:16px;
    classDef prompt fill:#F0EAFE,stroke:#7651B5,stroke-width:2px,color:#30204D,font-size:16px;
    classDef gpu fill:#FDECEF,stroke:#C24358,stroke-width:2px,color:#4B1E27,font-size:16px;
    class Q,API,ANSWER entry;
    class EMB,IDX,EVIDENCE,NO_EVIDENCE cpu;
    class SCORE decision;
    class PROMPT prompt;
    class BASE,ADAPTER,GENERATE gpu;
    style CPU fill:#F2FBF8,stroke:#20836B,stroke-width:2px
    style GPU fill:#FFF5F6,stroke:#C24358,stroke-width:2px
```

The request uses BGE-M3 on CPU to find relevant chunks. FastAPI adds evidence to the prompt when retrieval passes its threshold; otherwise, it sends the question alone to the QLoRA V6 model on GPU.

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

This is the verified baseline, not a claim that every lower specification will work.

```mermaid
flowchart TD
    H[Windows host] --> PS[PowerShell control scripts]
    H --> PY[Python 3.10 environment]
    H --> CPU[CPU for BGE-M3]
    H --> GPU[NVIDIA CUDA GPU - 8 GB VRAM]
    PY --> PKG[PyTorch, Transformers, PEFT, bitsandbytes, FastAPI, Uvicorn]
    CPU --> O[Ollama with bge-m3]
    GPU --> FT[Qwen2.5-3B plus V6 adapter]
    O --> IDX[1024-dimensional vectors plus SQLite chunks]
    FT --> READY[Hybrid runtime ready]
    IDX --> READY
```

### Hardware

- NVIDIA CUDA-capable GPU with 8 GB VRAM. The verified RTX 3060 runtime reported about 4.64 GB free after inference.
- CPU capacity for BGE-M3 so GPU memory remains available to QLoRA.
- Storage for the local model, adapter, and index. Verified assets included an approximately 5.9 GB model directory, a 672 MB vector file, and a roughly 60 MB adapter.
- System memory sufficient to memory-map the vector matrix and run the Python services.

### Software

- Windows, PowerShell, Python 3.10.11, and an NVIDIA driver.
- PyTorch 2.4.0 + CUDA 12.4, Transformers 4.46.3, PEFT 0.21.3, bitsandbytes 0.45.5, FastAPI 0.162.5, Uvicorn 0.54.0, NumPy 1.26.4, and Pydantic 2.14.4.
- Ollama 0.40.21 with `bge-m3` installed locally.

### Required local assets

| Asset | Role |
| --- | --- |
| `models/Qwen2.5-3B-Instruct/` | Local base model |
| `outputs/dxa-ft-v6-20261209-110559/adapter_owner_accepted_20261209-114446/` | V6 adapter and tokenizer |
| `data/semantic/hybrid_bge_m3_v1/vectors.npy` | Normalized 1024-dimensional vectors |
| `data/semantic/hybrid_bge_m3_v1/chunks.sqlite` | Semantic chunks and metadata |

## Deployment Architecture

```mermaid
flowchart TB
    B([Browser]) -->|HTTP · 8021| UI[Frontend and local proxy]
    UI -->|Search and answer requests| API[FastAPI behind Uvicorn · 8011]

    subgraph CPU[Retrieval services · CPU]
        direction LR
        O[Ollama<br/>BGE-M3] --> VI[(NumPy vector index<br/>+ SQLite chunks)]
    end

    subgraph GPU[Answer generation · NVIDIA GPU]
        direction LR
        BM[Qwen2.5-3B-Instruct<br/>4-bit NF4] --> AD[QLoRA V6 adapter] --> GEN[Inference]
    end

    API -->|Embed query| O
    VI -->|Relevant chunks| API
    API -->|Question + optional evidence| BM
    GEN -->|Generated answer| API
    API --> UI
    UI --> B

    classDef client fill:#E8F1FF,stroke:#3569B8,stroke-width:2px,color:#14243A,font-size:16px;
    classDef service fill:#F0EAFE,stroke:#7651B5,stroke-width:2px,color:#30204D,font-size:16px;
    classDef cpu fill:#E8F7F2,stroke:#20836B,stroke-width:2px,color:#123D35,font-size:16px;
    classDef gpu fill:#FDECEF,stroke:#C24358,stroke-width:2px,color:#4B1E27,font-size:16px;
    class B,UI client;
    class API service;
    class O,VI cpu;
    class BM,AD,GEN gpu;
    style CPU fill:#F2FBF8,stroke:#20836B,stroke-width:2px
    style GPU fill:#FFF5F6,stroke:#C24358,stroke-width:2px
```

BGE-M3 and the semantic index stay on CPU; the NVIDIA GPU runs the 4-bit base model with the V6 adapter. The frontend sends requests through FastAPI/Uvicorn and displays the generated answer.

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
`-- README.md
```

Virtual environments, models, adapters, datasets, vector files, SQLite indexes, checkpoints, logs, and generated results are ignored.

## How to Run

### 1. Prepare the runtime

Create `.venv-ft`, install a CUDA-compatible PyTorch build and the listed packages, then place the required local assets at the paths above. If paths differ, update the JSON files in `data/deployment/hybrid-v3/`.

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

Inference does not require retraining or rebuilding the semantic index.

## Scope and Limitations

- This is a source release; model weights, adapter weights, original knowledge, and the generated vector index are not included.
- The V6 adapter completed local inference and integrity checks. Independent technical correctness and production readiness are not claimed.
- Retrieval uses local BGE-M3 and a flat NumPy cosine-similarity index over 172,045 semantic chunks.
- The application is configured for loopback access. Authentication, TLS, public hosting, and production capacity planning are outside this release.

