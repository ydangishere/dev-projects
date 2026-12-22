## Dev Projects

## Featured fine-tuning + semantic retrieval system: DXA-FT

[**DXA-FT — QLoRA V6 + BGE-M3 Semantic Retrieval**](./dxa-ft/README.md) combines a fine-tuned Qwen2.5-3B adapter with CPU semantic retrieval over curated DXA DANA content. See the project README for the hybrid architecture, training parameters, runtime prerequisites, deployment design, and run instructions.

## Bank GenAI demos — hai bản demo cho khách hàng ngân hàng

| Demo | Dành cho | Nội dung |
| --- | --- | --- |
| [**Credit Copilot**](./bank-credit-copilot/README.md) | Chuyên viên thẩm định tín dụng | Đọc bộ hồ sơ vay → trích xuất kèm nguồn → 10 điều kiện tín dụng có trích điều khoản → tờ trình. Chạy với LLM thật (Qwen qua Ollama, qua LiteLLM), che dữ liệu bằng Presidio, Llama Guard, theo dõi bằng Langfuse, đo đạc bằng Prometheus/Grafana, chấm điểm bằng DeepEval; có docker-compose cho toàn bộ hệ thống |
| [**Trợ lý ảo ngân hàng**](./bank-virtual-assistant/README.md) | Khách hàng trên app | Chat tiếng Việt (có/không dấu, "500k", "1tr5") → số dư, chi tiêu theo nhóm, giao dịch → soạn lệnh chuyển tiền chỉ thực hiện khi khách nhập OTP; guardrail chặn bỏ qua OTP, prompt injection, người nhận lạ |

Cả hai chạy được **offline không cần API key**. LLM không tự tính số và không ra quyết định; mọi con số do code tính hoặc lấy từ API. **Dữ liệu, chính sách và core banking đều là giả lập.** Credit Copilot đã được chạy với Qwen 2.5 thật trên GitHub CI; trợ lý ảo mới chạy LLM với mock.

## MMS AI Checker — Hai sơ đồ chính

### 1. Flow cài đặt và chạy AI Checker

![MMS AI Checker - Installation and Run Flow](./mms-ai-checker/docs/install_flow.png)

### 2. Flow hoạt động của module AI Checker

![MMS AI Checker - AI Module Backend Processing Flow](./mms-ai-checker/docs/backend_flow.png)

**Phạm vi bản demo đang có code:** FastAPI, đọc TXT hoặc PDF/ảnh qua Gemini tùy chọn, tra quy định bằng RAG từ khóa, Rule Engine (YAML), Graph Retrieval cục bộ và đối chiếu bằng chứng bởi nhân viên. Qwen/vector search và kết nối ngân hàng thật chưa triển khai.

[README chi tiết](./mms-ai-checker/README.vi.md) · [English](./mms-ai-checker/README.md)

---

## Featured RAG agent: DXA — Motorbike Repair Assistant from YouTube

[**DXA Motorbike Repair Assistant (Tiếng Việt)**](./dxa-automative-agent/README.md) — answers Vietnamese motorbike-repair questions from 30 videos of the [@ydang7076](https://www.youtube.com/@ydang7076) channel: subtitles → cleaned segments → 53 symptom/cause/fix cases → hybrid BM25 + Gemini-embedding retrieval (Qdrant) → refusal gate → Gemini answer with an anti-fabrication number check → YouTube links that jump to the exact second. Includes a FastAPI backend, a web UI, and PNG [build-flow](./dxa-automative-agent/docs/flow.png) and [architecture](./dxa-automative-agent/docs/architecture.png) diagrams. **The offline path (TF-IDF + templates) is evaluated on author-written questions; a one-click Windows package (`DXA.exe`, no Python install) is built and smoke-tested in CI in offline mode; the Gemini path has so far been tested only with a mocked Gemini. Cases are provisionally reviewed, not yet checked by a mechanic.**

## Featured onboarding AI Agent: Linh — Contact Sync & Select to Invite

[**Linh Contact Onboarding AI Agent (MVP)**](./contact-onboarding-linh-agent/README.md) — runnable FastAPI backend and **simulated Linh AI persona** for two independent mobile referral onboarding paths: permission-gated in-app contact reading with separate backend sync consent, or native OS picker to select an invitee without broad address-book permission. Includes an illustrated [two-flow diagram](./contact-onboarding-linh-agent/diagrams/onboarding-flow.svg), optional **OpenAI gpt-4.1-mini**, offline rules, privacy-conscious demo storage, tests and a manual sharing gate. **Synthetic prototype only; no live phone contacts, real sending, or registration tracking.**

## Featured automation: Jira + Email Bug Triage AI Agent

[**Jira + Email Bug Triage AI Agent (Healthcare MVP)**](./jira-email-bug-triage-agent/README.md) — Python incident-report classification prototype for 15 healthcare bug scenarios, with the requested **Situation → Problem → Fix → Tools** checklist, two PNG diagrams, mocked Jira and Gmail inputs, optional AI classification, Markdown/JSON reports, tests, and a weekday GitHub Actions demo. **Not connected to live Jira/Gmail accounts; read-only integrations are opt-in for future users; no automated code fixes.**

## Featured AI feature: VietPay MMS Document Checker

[**MMS AI Checker — English**](./mms-ai-checker/README.md) · [**Tiếng Việt**](./mms-ai-checker/README.vi.md) — runnable Python/FastAPI document-checking prototype for the intended PVcomBank Card Center employee workflow in VietPay MMS: OCR/document extraction → local Markdown RAG → YAML-driven rules → Gemini explanation, with source/version evidence, a review UI, tenant/role checks, Docker, CI and tests. Includes PNG backend and employee UX flow diagrams. **Synthetic demo by default; optional Gemini integration requires a key; no live bank/MMS integration or production-delivery claim.** Module 1 now also includes deterministic local graph retrieval, optional Neo4j persistence, graph-assisted rule prioritization and per-finding provenance paths in the UI/API (see the [Graph Retrieval architecture](./mms-ai-checker/README.md#module-1-graph-retrieval--implemented-locally-optional-neo4j)). Vector embeddings/pgvector and transaction relationship lookup remain unimplemented. Transaction/payout explanation and general handling guidance are outside this build.

## Featured architecture: Bank Payment + Water AutoPay

[**Bank Payment + Water AutoPay — 45 API, Backend Flow, AI Agent Flow & API Protocol Diagram**](./bank-payment-water-autopay/README.md) — complete Payment → OTP → Debit → Balance → Notification → monthly water-bill AutoPay reference architecture. Includes `backend_flow.png`, `ai_agent_flow.png`, a REST/gRPC/WebSocket/Webhook/Kafka grouping diagram, a searchable 45-endpoint HTML guide, and an **offline simulation** (no actual bank payments).


### Featured automation: Jobs Multi-Agent

[**Jobs Multi-Agent — AI Job Hunter → Codex CV Tailor → ChatGPT Reporter**](./jobs-multi-agent/README.md) combines ChatGPT scheduled job research, a Google Drive JD/CV bridge and Windows Codex CLI to tailor copies of existing HTML CVs. Includes an illustrated [agent flow diagram](./jobs-multi-agent/docs/agent-flow.svg), PowerShell scripts and setup instructions. **Integration configured; end-to-end validation pending. No automatic job applications.**


## Standalone GitHub projects discovered in portfolio re-audit

The projects below are in **separate GitHub repositories** (not copies of this monorepo). They should be evaluated on their actual implementation and authorship before being described as customer-delivered or production systems.

| Project | Architectural relevance | Verified scope |
| --- | --- | --- |
| [CaptoGPT / Live Caption RAG Assistant](https://github.com/ydangishere/captogpt) | **Highest priority for RAG portfolio** | Local Markdown section retrieval with lexical ranking → relevant snippets in OpenAI prompt; role-specific knowledge and tests. **No vector database or model training.** |
| [ScrapeNeatly](https://github.com/ydangishere/scrapeneatly) | Browser-based data ingestion + schema-constrained LLM extraction | Playwright HTML acquisition + OpenAI/OpenRouter JSON extraction. No embedding/vector RAG; confirm project authorship and operational tests before CV ownership claims. |
| [AIJobScraper](https://github.com/ydangishere/aijobscraper) | Multi-source data ingestion and AI job filtering | Scraping → LLM filtering → Excel; README references an upstream AIJobScraper repository, so treat as reference/adaptation until original contribution is established. |
| [AI Hotjar 2](https://github.com/ydangishere/aihotjar2) | Conceptual AI-based UI behavior analysis | Reader and simulated click behavior use mock data; **not** a validated GPT-4 Vision or user-analytics implementation. |
| [React Component CI](https://github.com/ydangishere/react-component-ci) | Code testing / CI foundation | React/Jest/GitHub Actions sample; useful supporting engineering evidence but not an AI architecture case study. |

**Verified standalone RAG flow (one horizontal line):** `Windows Live Captions → Question/domain detection → Local Markdown keyword retrieval → Bounded context → GPT → Answer`.

**Portfolio hygiene:** [CaptoGPT Enter](https://github.com/ydangishere/captogpt-enter) is an older related version without the documented knowledge-base architecture; do not double-count it as a distinct RAG system. Forked repositories such as [AutoGPT](https://github.com/ydangishere/AutoGPT) are not evidence of independent authorship. The [AutoGPT YouTube summarizer pull request](https://github.com/Significant-Gravitas/AutoGPT/pull/12987) was closed **without merging**, so describe it as a proposed contribution, not a merged feature.

## Solution Architecture Portfolio (implementation-backed case studies)

The following links show **Solution Architecture Reviews** added to existing project READMEs. Each review distinguishes the implemented flow from architecture decisions, security/performance/cost trade-offs, measurable quality checks and production hardening still required. Architecture documentation is **not evidence of production deployment** or client-delivered outcomes.

| Architecture focus | Project | Evidence and limitation |
| --- | --- | --- |
| Human-governed AI orchestration | [Team Workflow Agent](./team-workflow-agent/README.md#solution-architecture-review-implementation-backed) | Approval gates, specialist advisory prompts, Figma context retrieval, audit records; local-only MVP |
| AI coding-agent enablement | [Website Builder Agent](./website-builder-agent/README.md#solution-architecture-review-implementation-backed) | GPT/Claude concepts, opt-in Codex CLI, nine-stage reviews; no autonomous production publish |
| AI-assisted code review | [Long-run Risk Scanner](./longrun-risk-scanner/README.md#solution-architecture-review-implementation-backed) | Java risk rules, bounded source-context retrieval, optional LLM verification; not vector RAG |
| Real-time model integration | [Voice AI MVP](./voice-ai-mvp/README.md#solution-architecture-review-implementation-backed) | Ephemeral Realtime credential + browser WebRTC; live end-to-end test pending |
| Governed decision-support simulation | [VietPay P2P Lending AI MVP](./vietpay-p2p-lending-ai-mvp/README.md#solution-architecture-review-implementation-backed) | Spring Boot, Kafka, Spark, Ray, LangGraph; mock evidence, no credit decision |
| Stream processing architecture | [VietPay Payment Streaming MVP](./vietpay-payment-streaming-mvp/README.md#solution-architecture-review-implementation-backed) | Transaction outbox → Kafka → Spark → Ray; simulator, not production bank integration |
| Distributed service design | [Microservices](./microservices/README.md#solution-architecture-review-implementation-backed) | Authentication, REST, Kafka, Redis, Elasticsearch, CI workflows |
| Workflow orchestration | [TradingView Airflow MVP](./tradingview-airflow-mvp/README.md#solution-architecture-review-implementation-backed) | Secure webhook and two-alert matching scaffold; AI research/risk/report not implemented |
| Transactional integrity | [Payment Transaction API](./payment-transaction-api/README.md#solution-architecture-review-implementation-backed) | Idempotency-key contract and PostgreSQL transactional workflow |
| SaaS webhook integration | [Stripe Webhook Demo](./stripe-webhook-demo/README.md#solution-architecture-review-implementation-backed) | Signature check, event-ID deduplication, local audit/test flow |

**RAG-style flows (single horizontal line each):**

- **Source-code context retrieval, Long-run Risk Scanner:** `Risk finding → Nearby Java code + symbol references → Bounded context pack → Optional LLM review → Reconciled finding`.
- **Read-only Figma context, Team Workflow Agent:** `Requirements + change log → Optional Figma text fetch → Specialist LLM review → Advisory report → Human approval`.

These are **non-vector retrieval-augmented context patterns**. No dedicated end-to-end vector database RAG system (embeddings → vector search → reranking → grounded answer) is currently implemented in this monorepo. Other projects should not be represented as RAG deployments.

### How to present the work in a solution-architect interview

Explain **the business problem → why this architecture → what code runs today → security and cost trade-offs → how you would validate at production scale**. Use repository source and tests as implementation evidence and clearly label simulations, untested integrations and future designs. The portfolio alone does not verify customer workshops, live production delivery, cloud costs or operational service levels.

This monorepo collects several backend and AI-related projects from the `ydangishere` GitHub account.

### Included sub-projects

- **AI Backend Job Finder** (`aibackendjob_finder`): Desktop app that scrapes TopCV/ITviec job listings and uses an LLM to filter backend positions.  
  - Monorepo folder: [`aibackendjob_finder`](https://github.com/ydangishere/dev-projects/tree/main/aibackendjob_finder)  
  - Original repo: `https://github.com/ydangishere/aibackendjob_finder`

- **Payment Transaction API** (`payment-transaction-api`): FastAPI-based payment/order API with idempotency keys, PostgreSQL, and Redis caching.  
  - Monorepo folder: [`payment-transaction-api`](https://github.com/ydangishere/dev-projects/tree/main/payment-transaction-api)  
  - Original repo: `https://github.com/ydangishere/payment-transaction-api`

- **Microservices** (`microservices`): Node.js/TypeScript microservices system (Auth, People, Case) with PostgreSQL, Redis, Kafka, and Elasticsearch.  
  - Monorepo folder: [`microservices`](https://github.com/ydangishere/dev-projects/tree/main/microservices)  
  - Original repo: `https://github.com/ydangishere/microservices`

- **AI Email Router** (`AIemailrouter`): Python desktop app that classifies emails by intent using an LLM and can send results to Telegram.  
  - Monorepo folder: [`AIemailrouter`](https://github.com/ydangishere/dev-projects/tree/main/AIemailrouter)  
  - Original repo: `https://github.com/ydangishere/AIemailrouter`

- **Case Mini Backend** (`case-mini-backend`): Java/Spring Boot mini case/order backend with CRUD, validation, pagination, and Redis caching.  
  - Monorepo folder: [`case-mini-backend`](https://github.com/ydangishere/dev-projects/tree/main/case-mini-backend)  
  - Original repo: `https://github.com/ydangishere/case-mini-backend`

- **Shopify Speed & Conversion** (`shopify-speed-conversion`): Dawn-based Shopify theme focused on speed optimization and conversion.  
  - Monorepo folder: [`shopify-speed-conversion`](https://github.com/ydangishere/dev-projects/tree/main/shopify-speed-conversion)  
  - Original repo: `https://github.com/ydangishere/shopify-speed-conversion`

- **Shopify Automation** (`shopify-automation`): Node.js service that syncs Shopify orders to Supabase via webhooks.  
  - Monorepo folder: [`shopify-automation`](https://github.com/ydangishere/dev-projects/tree/main/shopify-automation)  
  - Original repo: `https://github.com/ydangishere/shopify-automation`

- **TradingView Alerts to Telegram** (`AIautomationbot`): Python app that opens TradingView, screenshots each alert, and sends them via Telegram.  
  - Monorepo folder: [`AIautomationbot`](https://github.com/ydangishere/dev-projects/tree/main/AIautomationbot)

- **Mini Payment Gateway Simulation** (`nextjs-payment`): Next.js demo of payment flow (create → redirect → callback → verify → update DB) with SQLite, idempotency, and admin token protection.  
  - Monorepo folder: [`nextjs-payment`](https://github.com/ydangishere/dev-projects/tree/main/nextjs-payment)

- **SSO Mini** (`sso`): Spring Boot SSO system. Login once, use many apps. Auth service (IdP) + 2 client apps (app-a, app-b) with JWT.  
  - Monorepo folder: [`sso`](https://github.com/ydangishere/dev-projects/tree/main/sso)

- **AI Video Maker Auto** (`videomakerauto`): Python pipeline to create videos from a topic. GPT → ElevenLabs → MoviePy. Pull, run `run.bat` (Windows) or `run.sh` (Mac/Linux), enter API keys + topic, done. No manual install.  
  - Monorepo folder: [`videomakerauto`](https://github.com/ydangishere/dev-projects/tree/main/videomakerauto)

- **Long-run Risk Scanner** (`longrun-risk-scanner`): Local-first Python CLI + Tkinter GUI for long-term Java/Spring Boot risk patterns (SQLite, optional OpenAI-compatible verify). Run `CHAY_SCAN.bat` / `CHAY_SCAN.sh` or `python app/main.py gui`. Copy `.env.example` → `.env` for API keys (never commit `.env`).  
  - Monorepo folder: [`longrun-risk-scanner`](https://github.com/ydangishere/dev-projects/tree/main/longrun-risk-scanner)

- **Assessment Billing Demo** (`assessment-billing-demo`): Full stack portfolio app with FastAPI backend and Vue 3 + TypeScript SPA for user assessments and billing usage tracking. Includes Docker Compose and pytest API tests.  
  - Monorepo folder: [`assessment-billing-demo`](https://github.com/ydangishere/dev-projects/tree/main/assessment-billing-demo)

- **Stripe Webhook Demo** (`stripe-webhook-demo`): FastAPI microservice for Stripe webhook signature verification, idempotent event processing, and audit logging. Includes Docker Compose, pytest, and Stripe CLI testing guide.  
  - Monorepo folder: [`stripe-webhook-demo`](https://github.com/ydangishere/dev-projects/tree/main/stripe-webhook-demo)

- **AI-Assisted DAST Pipeline** (`pentest-dast-runpod`): automated DAST (Katana + OWASP ZAP + Nuclei) on a RunPod Linux CPU pod, driven by a Windows UI (`run.bat`) and a rule-based PowerShell orchestrator. AI models (Ollama on RunPod GPU) are used in only two places: writing the Vietnamese report (`qwen2.5`) and an optional AI operator terminal (`qwen3.6` via Claude Code CLI). Not multi-agent. Pods deleted on finish. Architecture diagram + step-by-step guide in the README. **Only scan apps you own or are allowed to test.**  
  - Monorepo folder: [`pentest-dast-runpod`](https://github.com/ydangishere/dev-projects/tree/main/pentest-dast-runpod)

Each subfolder in this repo corresponds to one of the original projects, contains its own `README.md`, and links back to the source repository.

## YouTube AI Agent (Airflow + Telegram)

- **[YouTube Comment AI Agent](youtube-airflow-agent/README.md)** — YouTube Data API v3 → Airflow (00:00 / 12:00, Asia/Ho_Chi_Minh) → SQLite deduplication → optional OpenAI comment analysis → Telegram. Local Docker MVP, no automatic YouTube replies. **[Hướng dẫn tiếng Việt](youtube-airflow-agent/README.vi.md)** | **[English documentation](youtube-airflow-agent/README.en.md)**.
