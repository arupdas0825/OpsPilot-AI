# OpsPilot AI 2.0 — Security & Compliance Architecture

## 1. Identity, Authentication & Access Control
- **Password Hashing:** `hashlib.scrypt` (`N=16384, r=8, p=1`) with per-user 16-byte random salt and constant-time comparison (`hmac.compare_digest`).
- **Multi-Factor Authentication (MFA):** RFC 6238 TOTP (`pyotp`) with `otpauth://` provisioning URIs and login enforcement.
- **Enterprise SSO (OAuth 2.0 / OIDC):** Microsoft Entra ID authorization URL builder + JWT/OIDC assertion verification (`python-jose`), plus a demo-only OIDC assertion flow disabled when `DEMO=false`.
- **RBAC Roles:** `manager`, `supervisor`, `executive`, `auditor`, enforced on every API route.

## 2. Multi-Tenant Data Isolation
- Every tenant (`Tenant` table) isolates `Sop`, `Ticket`, `VoiceSession`, `QaReview`, `CrmConnector`, `CrmSyncLog`, `EvalRun`, `TrainingSession`, `User`, and `Audit` records via `tenant_id`.
- Executives and supervisors are strictly bound to their assigned `tenant_id`.

## 3. Sensitive Data Protection (Indian PII + Presidio-Compatible Engine)
- `backend/core/security.py` runs `analyze_pii()` before database persistence and before any external LLM inference:
  - **Indian PAN** (`[PAN]`)
  - **Indian Aadhaar** (`[AADHAAR]`)
  - **Indian GSTIN** (`[GSTIN]`)
  - **Bank IFSC** (`[IFSC]`)
  - **UPI IDs** (`[UPI]`)
  - **Email addresses** (`[EMAIL]`)
  - **Account/OTP/CVV/PIN secrets** (`[SECRET]`)
  - **Phone / Card numbers** (`[NUMBER]`)
- Connector credentials and secrets are encrypted at rest with **Fernet symmetric encryption** derived from `AUDIT_SECRET`.

## 4. Tamper-Evident Audit Logging & External Archival
- SQLite `UPDATE` and `DELETE` triggers (`prevent_UPDATE`, `prevent_DELETE`) enforce append-only audit persistence.
- Each `Audit` row stores an HMAC-SHA256 `seal` chained to the previous row (`prev`).
- `POST /api/audit/export` verifies chain integrity and exports a new tenant-scoped JSONL snapshot to `AUDIT_ARCHIVE_DIR`.

## 5. Observability & Production Hardening
- **Prometheus Metrics:** `GET /api/metrics/prometheus` requires a manager or auditor bearer token and exposes workspace ticket, automation, escalation, voice session, and QA gauge/counter metrics.
- **Security Headers:** `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store`, strict `Content-Security-Policy`.
- **Container & K8s Security:** Non-root user (`10001`), read-only root filesystem, `cap_drop: [ALL]`, `no-new-privileges`, liveness/readiness probes.

## Operational limits

The HMAC chain covers the whole installation. New entries bind the tenant ID into signed detail. PostgreSQL uses a transaction advisory lock for writes and audit triggers. A privileged database administrator can still alter storage. Keep external signed backups under separate access controls. A filtered checkpoint contains only one workspace and cannot verify the entire chain by itself.

The Entra flow simulates login in demo mode. The URL builder alone does not implement production SSO. Protect database storage including TOTP seeds and connector URLs. Pattern masking cannot identify every personal detail. Browser speech recognition may send audio to a browser provider before the application receives a transcript. Use typed synthetic turns unless processing is approved.
