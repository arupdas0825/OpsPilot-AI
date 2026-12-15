# OpsPilot AI

An independent multilingual customer support prototype for a Kolkata operations team. It combines a React dashboard with FastAPI, SQLAlchemy, BM25, FAISS and scikit-learn. The local demo uses fictional policies and orders. No Startek systems or real customer records are included.

![Manager overview with SLA timers and review queue](frontend/public/tour/overview.webp)

## Public product tour

[Try the interactive tour](https://opspilot-arup-demo.curlybeacon16.chatgpt.site). Pick English, বাংলা or हिन्दी, then try Escalation. The sampler compares normalized questions against fictional approved FAQs in the browser. Unmatched questions demonstrate human review. The four workspace views are screenshots from the local demo.

To host the isolated tour, run `cd frontend && npm ci && npm run build:tour` and serve only `frontend/dist-tour` at the web root. The tour has no backend or sign-in. Use the full app below for authenticated tasks.

## Run locally

Use a fresh checkout. The first run downloads packages. Open http://127.0.0.1:8000 and choose **Open demo workspace → Manager demo**. Keep the demo on localhost.

| Environment | Start | Stop |
| --- | --- | --- |
| Windows with Docker Desktop running Linux containers | run.bat | docker compose down |
| Linux or macOS with Docker Compose v2 | sh setup.sh | docker compose down |
| Windows with Python 3.12 and Node 24 | run.bat --native | Ctrl+C |
| Linux with Python 3.12, venv, libgomp1 and Node 24 | sh setup.sh --native | Ctrl+C |

Native launch rebuilds the UI and reads exported environment variables. Compose reads .env and keeps data in the operations volume. For scanned PDFs install Tesseract with the required language packs. The Dockerfile installs English, Bengali and Hindi. Text PDFs work without OCR. Verify extracted text before approving a policy.

If the workspace is offline, start the backend and select **Retry**. For a configured account, choose **Sign in**. Inside the workspace use **Find a tool** or Ctrl+K (Cmd+K on macOS), type a keyword, then press Enter. Escape closes the search.

Demo usernames are manager, executive, supervisor and auditor. Each local password is the username followed by **-local-5c!**. Never expose these accounts or demo SSO on a public server.

## Try the workflow

1. In New Interaction, submit “পাসওয়ার্ড ভুলে গেছি”. Inspect the approved reply and citation. Submit “My card was stolen” and open the review queue.
2. In Security & Compliance Center switch to co-pilot mode. Submit “How do I track my order?” and review the draft in Executive View. Restore autopilot before trying the voice demo. Use separate logins to validate permissions. The manager preview retains manager credentials.
3. In Voice Studio start a call. Use the Bengali quick turn and then 45678 for a fictional order lookup. Finish the call and inspect the ticket and QA record. A transfer request stays flagged for human review even if the caller continues speaking.
4. In Knowledge Intelligence upload data/Notification_Preferences_Demo.pdf. Copy approved answer text from the extracted source, supply a question and language, then publish. Check the citation in the retrieval panel.
5. In Evaluation Lab run the synthetic replay. Compare eligible replies with actual resolved cases on the dashboard. In Cost & ROI Analytics adjust review time and exchange rate, then export the assumptions and projection.
6. Use Security & Compliance Center to download the workspace CSV for an IST date. The scheduler also writes daily snapshots under STATE_DIR.

## Verify changes

From the repository root in a disposable Python 3.12 environment with Node 24:

~~~sh
python -m pip install -r backend/requirements.txt
(cd backend && python -m unittest discover -s tests -v)
(cd frontend && npm ci && npm run build)
python scripts/benchmark.py
python -m pip install playwright
python -m playwright install chromium
python scripts/browser_smoke.py
~~~

The browser script starts a disposable demo on port 8129. Keep that port free. CHROME can select an existing Chromium executable. For PostgreSQL, set TEST_DATABASE_URL to an empty disposable postgresql+psycopg database before the test command. Tests insert records and exercise database triggers. Never use a live database.

## Integration boundaries

- Demo managers and auditors can change workspaces. Operational settings are global. Outside demo, the built-in accounts and signed intake use workspace 1. Use a separate installation and secrets per client.
- A live installation needs DEMO=false, a fresh volume, six distinct secrets of at least 16 characters from .env.example and an HTTPS DELIVERY_URL. Keep demo credentials out of service. Use TLS termination, restricted ingress and egress, backups and approved policies before connecting real systems.
- POST /api/webhook accepts JSON with external, text and channel. Sign the raw bytes using HMAC-SHA256 with WEBHOOK_SECRET over the ASCII Unix timestamp, a dot and the body. Send the lowercase hex digest in X-Signature and timestamp in X-Timestamp. Event IDs must be globally unique. Delivery uses the same signing convention. The relay must return confirmed=true, the original idempotency_key and a non-empty receipt. An uncertain result goes to Reconcile for provider verification.
- The marketplace sends explicit test events. Local sandbox dispatches are simulated. Live HTTPS tests require CONNECTOR_HOSTS (exact comma-separated hostnames) and approved provider configuration. Some providers require a custom gateway to supply recipients or transform payloads. Ticket delivery always uses the signed relay. No external provider certification or production SSO is claimed.
- Use postgresql+psycopg:// for DATABASE_URL. The optional Compose profile starts auxiliary services but does not configure the application automatically. Redis is not required. Kubernetes requires a locally loaded opspilot-ai:2.0.1 image or your registry reference, an opspilot-secrets Secret and a default storage class. Keep a single replica for the in-process scheduler.

[Architecture](docs/TECHNICAL_ARCHITECTURE.md) · [Evaluation](docs/EVALUATION_REPORT.md) · [ROI](docs/ROI_REPORT.md) · [Security](docs/SECURITY_AND_COMPLIANCE.md) · [Pitch](docs/STARTEK_PITCH_DECK.md)
