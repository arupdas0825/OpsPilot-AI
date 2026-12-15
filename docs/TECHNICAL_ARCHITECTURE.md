# OpsPilot AI 2.0 — Technical Architecture Document

**Tagline:** *Automate routine conversations. Empower human expertise.*

## 1. System Overview
OpsPilot AI 2.0 is a full-stack, multi-tenant Enterprise CX Automation Platform built on **FastAPI**, **React + Vite + Tailwind**, **SQLAlchemy** (SQLite / PostgreSQL), **FAISS**, **scikit-learn**, and **WebSockets**.

```mermaid
flowchart TD
    A[Customer Interaction: Voice WS / Chat / Email / WhatsApp / Ticket] --> B[SupervisorAgent]
    B --> C[VoiceAgent]
    B --> D[ChatAgent]
    B --> E[EmailAgent]
    C --> F[KnowledgeAgent: Hybrid BM25 + FAISS + Rerank + Order DB]
    D --> F
    E --> F
    F --> G[ComplianceAgent: Indian PII + Injection + Policy Gate]
    G -->|Approved| I[CRMAgent: Zendesk / Freshdesk / Salesforce / Webhook]
    G -->|Escalated / Review| J[EscalationAgent: Human Escalation Hub]
    I --> K[QualityAgent: 5-Dimension QA Scorecard]
    J --> K
    K --> L[AnalyticsAgent: Audit Seal + ML Predictive Ops + Dashboard]
```

## 2. Core Subsystems

### 2.1 Multi-Agent Orchestrator (`backend/services/agents.py`)
- Implements a typed `StateGraph` with conditional routing, tool execution, and per-hop latency tracing persisted on `tickets.agent_trace`.
- **10 Specialized Agents:** `SupervisorAgent`, `VoiceAgent`, `ChatAgent`, `EmailAgent`, `KnowledgeAgent`, `ComplianceAgent`, `CRMAgent`, `EscalationAgent`, `QualityAgent`, `AnalyticsAgent`.

### 2.2 Real-Time AI Voice Agent (`backend/services/voice.py` + `VoiceStudioPage`)
- Bidirectional WebSocket (`/api/ws/voice/{session_id}`) + REST fallback.
- Browser Web Audio API pipeline with high-pass noise filter (120 Hz), microphone level meter, `SpeechRecognition` + `speechSynthesis` (`bn-IN`, `hi-IN`, `en-IN`), and instant **barge-in / customer interruption** handling.
- Fictional demo order lookups (e.g., `#45678`) with automatic post-call QA scoring and `CrmSyncLog` persistence.

### 2.3 Advanced Hybrid RAG Knowledge System (`backend/rag/index.py`)
- Combines **FAISS `IndexFlatIP`** dense vectors (with cross-lingual concept expansion across English, Hindi, Bengali, Hinglish, and Banglish), **Okapi BM25** with smooth saturation normalization, and a **weighted feature reranker**.
- Supports page-level PDF extraction (`pypdf`), scanned-page detection with optional Tesseract OCR, SOP revision lineage, policy expiration enforcement, conflict detection, and knowledge gap clustering.

### 2.4 Predictive Operations Intelligence (`backend/services/ml_analytics.py`)
- **Volume & Peak-Hour Forecasting:** `scikit-learn` `GradientBoostingRegressor` trained on cyclical hour/day-of-week diurnal features + occupancy-based staffing estimate.
- **SLA Breach & Escalation Risk:** `GradientBoostingClassifier` using simulated labels in demo mode only.
- **Repeat Complaint Detection:** `TfidfVectorizer` + cosine similarity clustering.

### 2.5 Enterprise Integrations (`backend/services/integrations.py`)
- Unified integration layer for **Zendesk**, **Freshdesk**, **Salesforce**, **Gmail**, **Microsoft Outlook**, **WhatsApp Business**, **Microsoft Teams**, and **Slack**, supporting both Fernet-encrypted live HTTPS credentials and deterministic local sandbox dispatches.

Voice WebSocket clients send a JSON object with a token field as the first frame. Wait for connected, then send turn, interrupt or end events. The server rechecks authorization per event and shares validation and completion with the REST endpoints. A call that requests escalation remains pending for an executive. Otherwise its notes go through the signed delivery worker. Demo receipts are simulated.

The volume model uses up to 14 days of completed workspace hours aligned to IST. With less than seven days it shows a labeled synthetic baseline in demo mode and waits for data outside the demo. Staffing is a scenario using 6 minutes handling time and 80% occupancy. Risk classifiers use synthetic labels and are disabled outside demo.
