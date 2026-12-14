# OpsPilot AI 2.0 — Enterprise CX Automation Platform

> **Automate routine conversations. Empower human expertise.**

OpsPilot AI 2.0 is a full-stack, multi-tenant Enterprise CX Automation Platform designed for high-volume multilingual BPO operations (English, Hindi, Bengali, Hinglish, Banglish). Built with **FastAPI**, **React + Tailwind + Recharts**, **FAISS**, **scikit-learn**, **SQLAlchemy**, and **WebSockets**.

---

## Core Capabilities (2.0 Enterprise Upgrade)

1. **Real-Time AI Voice Agent (`/api/ws/voice/{id}` & AI Voice Calling Studio)**
   - Live bidirectional WebSocket voice pipeline + REST fallback.
   - Browser Web Audio API noise suppression (120 Hz high-pass filter + RMS VAD meter), `SpeechRecognition` + `speechSynthesis` (`bn-IN`, `hi-IN`, `en-IN`), customer interruption (**barge-in**), automatic language detection, verified SQLite order lookups (e.g., `#45678`), human agent transfer, and automatic post-call CRM sync & QA scoring.
2. **10-Agent Multi-Agent Architecture (`backend/services/agents.py`)**
   - Stateful `StateGraph` orchestrator coordinating `SupervisorAgent`, `VoiceAgent`, `ChatAgent`, `EmailAgent`, `KnowledgeAgent`, `ComplianceAgent`, `CRMAgent`, `EscalationAgent`, `QualityAgent`, and `AnalyticsAgent` with full execution traces.
3. **Advanced Hybrid RAG Knowledge System (`backend/rag/index.py`)**
   - Cross-lingual concept-expanded FAISS vector search + saturation-normalized BM25 + cross-encoder reranking (handles Banglish/Hinglish like `"Amar parcel ekhono aseni, ki korbo?"` against English SOPs).
   - Page-level PDF extraction & citations, scanned-page detection with optional OCR (`pytesseract`), SOP versioning, policy expiration, conflict detection, and knowledge gap mining.
4. **8 Enterprise Integrations (`backend/services/integrations.py`)**
   - **Zendesk**, **Freshdesk**, **Salesforce**, **Gmail**, **Microsoft Outlook**, **WhatsApp Business**, **Microsoft Teams**, and **Slack** — supporting Fernet-encrypted live HTTPS credentials and deterministic local sandbox dispatches.
5. **AI Quality Assurance & 9-Scenario Training Simulator**
   - Automated 5-dimension QA scoring (`Communication`, `Empathy`, `SOP Adherence`, `Resolution Accuracy`, `Customer Handling`), missed SOP diagnostics, suggested better responses, and supervisor review sign-off.
   - Interactive roleplay simulator across 9 customer scenarios with live patience meter and supervisor-reviewable scorecards.
6. **1,000-Interaction AI Evaluation Lab & Business ROI Calculator**
   - Live reproducible 1,000-case multilingual benchmark measuring accuracy, hallucination rate, escalation recall, PII recall, P50/P95 latency, token footprint, and failure analysis.
   - Interactive financial & capacity ROI simulator with 12-month projections.
7. **Predictive Operations Intelligence (`scikit-learn` + `pandas`)**
   - 24-hour volume & Erlang-C staffing forecast (`GradientBoostingRegressor`), SLA breach & escalation risk classifiers (`GradientBoostingClassifier`), CSAT risk scoring, and TF-IDF repeat complaint clustering.
8. **Enterprise Security & 15-Page Dashboard**
   - Multi-tenant isolation, Indian PII + Presidio-compatible masking (`PAN`, `Aadhaar`, `UPI`, `GSTIN`, `IFSC`, `Phone`, `Email`, `Secret`), RFC 6238 TOTP MFA (`pyotp`), Microsoft Entra ID OIDC helpers, HMAC-chained append-only audit log with JSONL checkpoint export, Prometheus metrics (`/api/metrics/prometheus`), Docker + PostgreSQL/Redis Compose profile, Kubernetes manifests (`deploy/k8s/`), and GitHub Actions CI.

---

## 15 Functional Dashboard Pages
`01` Executive Overview · `02` Live AI Command Center · `03` AI Voice Calling Studio · `04` Omnichannel Inbox · `05` Autonomous Ticket Queue · `06` Human Escalation Hub · `07` Knowledge Intelligence · `08` Quality Assurance · `09` AI Training Simulator · `10` Predictive Analytics · `11` Workforce Management · `12` AI Evaluation Lab · `13` Integration Marketplace · `14` Cost & ROI Analytics · `15` Security & Compliance Center

---

## Quick Start (Localhost)

### Native Mode (Windows / macOS / Linux, Python 3.12+)
1. Build frontend (already prebuilt in `frontend/dist/`):
   ```sh
   cd frontend
   npm ci
   npm run build
   ```
2. Install backend dependencies and run tests:
   ```sh
   python -m venv .venv
   # Windows: .venv\Scripts\python.exe -m pip install -r backend\requirements.txt
   cd backend
   ..\.venv\Scripts\python.exe -m unittest discover -s tests -v
   ..\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
   ```
3. Open **http://127.0.0.1:8000** (API docs: **http://127.0.0.1:8000/docs**).

### Demo Credentials (Synthetic Local Mode Only)
- **Manager:** `manager` / `manager-local-5c!`
- **Executive:** `executive` / `executive-local-5c!`
- **Supervisor:** `supervisor` / `supervisor-local-5c!`
- **Auditor:** `auditor` / `auditor-local-5c!`

---

## Documentation & Pitch Package
- [Technical Architecture](docs/TECHNICAL_ARCHITECTURE.md)
- [AI Evaluation Report (1,000-Case Benchmark)](docs/EVALUATION_REPORT.md)
- [Business ROI Report](docs/ROI_REPORT.md)
- [Security & Compliance](docs/SECURITY_AND_COMPLIANCE.md)
- [Startek Pitch Deck & 45-Second Pitch](docs/STARTEK_PITCH_DECK.md)
