# Voice AI MVP

React + TypeScript frontend, NestJS backend, OpenAI Realtime API over WebRTC.

## Storyboard — 8 cảnh

![Voice AI MVP — 8 cảnh minh họa cách bật mic, mở phiên, nói chuyện với AI, chen lời và kết thúc](./docs/storyboard.svg)

## Conversation flow

End-to-end voice flow (conceptual): mic audio → streaming STT → LLM → streaming TTS → voice output; server VAD handles turn detection/barge-in, and WebRTC carries the session.

## Requirements
- Node.js 20+
- OpenAI API key with Realtime API access

## Run locally
1. `cd voice-ai-mvp/backend`
2. Copy `.env.example` to `.env` and set `OPENAI_API_KEY`.
3. `npm install && npm run dev`
4. In another terminal: `cd voice-ai-mvp/frontend`
5. `npm install && npm run dev`
6. Open http://localhost:5173

## Features
- Start/stop voice conversation, mute/unmute
- WebRTC browser-to-OpenAI streaming
- Server-side session credentials; API key stays in backend
- Server VAD turn detection and interruption
- Live text transcripts (subject to Realtime event availability)

## Status
Prototype code, not yet end-to-end tested with a real API key or browser microphone.
Do not commit `.env` or API keys.

---

## Solution Architecture Review (implementation-backed)

**Business problem:** Provide low-latency spoken interaction while keeping a long-lived OpenAI API key off the browser.

![Kiến trúc Voice AI MVP. React lấy khóa phiên ngắn hạn qua NestJS, rồi trao đổi âm thanh và nhận sự kiện chép lời trực tiếp với OpenAI Realtime qua WebRTC.](./docs/architecture.svg)

**Architecture decisions**
- **Separation of trust:** The NestJS backend holds the API key and requests an ephemeral client secret; only the short-lived value reaches the browser for WebRTC negotiation.
- **Interaction:** React manages microphone tracks, peer connection, data channel, server VAD (voice activity detection), interruption, lifecycle cleanup and streaming transcript events.
- **Trade-off:** Realtime WebRTC reduces custom STT/TTS orchestration but makes runtime quality, latency, audio-event compatibility and provider cost dependent on the Realtime API.
- **Evaluation plan:** Measure connection-success rate, turn latency, interruptions, transcript accuracy, dropped calls and cost/minute only after live testing.
- **Production path:** Add authentication, consent and retention rules, abuse/rate limits, credential throttling, reconnect strategy, supported browser matrix, monitoring and automated end-to-end tests.


## Các lớp bảo vệ theo luồng

![Sáu lớp bảo vệ của Voice AI MVP, từ cấp quyền micro, giữ khóa API ở máy chủ và cấp khóa phiên ngắn hạn đến kết nối WebRTC, hiển thị bản chép lời và đóng phiên. Sơ đồ cũng nêu giới hạn của bản MVP.](./docs/security-flow.svg)


## Công cụ đo đạc theo luồng

![Voice AI MVP. Điểm gắn đề xuất cho Langfuse (theo dõi từng phiên), Prometheus và Grafana (số liệu vận hành), DeepEval và script (chấm ngoại tuyến), cùng nhật ký sự kiện theo phiên.](./docs/measurement-flow.svg)

Các công cụ trong sơ đồ là **đề xuất tích hợp**. Điểm đo phía trình duyệt cần thu riêng vì âm thanh truyền trực tiếp qua WebRTC giữa trình duyệt và OpenAI Realtime.

**RAG status:** No document retrieval, embeddings or vector-based RAG is implemented.

**Status:** Frontend/backend prototype code only; README explicitly states it has **not** been end-to-end tested with a live API key and microphone.
