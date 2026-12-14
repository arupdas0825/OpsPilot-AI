import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STATE = Path(os.getenv("STATE_DIR", ROOT / "state"))
STATE.mkdir(parents=True, exist_ok=True)
DEMO = os.getenv("DEMO", "true").lower() == "true"


def setting(key, default=""):
    value = os.getenv(key, default if DEMO else "")
    if len(value) < 16 or (not DEMO and value == default):
        raise RuntimeError("Set a unique secret of at least 16 characters for " + key)
    return value


MANAGER = setting("MANAGER_PASSWORD", "manager-local-5c!")
EXEC = setting("EXECUTIVE_PASSWORD", "executive-local-5c!")
AUDIT = setting("AUDIT_SECRET", "demo-only-audit-key")
HOOK = setting("WEBHOOK_SECRET", "demo-only-hook-key")
SUPERVISOR = os.getenv("SUPERVISOR_PASSWORD", "supervisor-local-5c!" if DEMO else MANAGER)
AUDITOR = os.getenv("AUDITOR_PASSWORD", "auditor-local-5c!" if DEMO else MANAGER)

if len({MANAGER, EXEC, AUDIT, HOOK}) != 4:
    raise RuntimeError("Use distinct secrets")

TARGET = os.getenv("DELIVERY_URL", "")
LLM = os.getenv("LLM_URL", "https://api.openai.com/v1/chat/completions")
KEY = os.getenv("LLM_API_KEY", "")
MODEL = os.getenv("LLM_MODEL", "gpt-4.1-mini")
ELEVENLABS_KEY = os.getenv("ELEVENLABS_API_KEY", "")
ELEVENLABS_VOICE = os.getenv("ELEVENLABS_VOICE_ID", "21m00Tcm4TlvDq8ikWAM")

DATABASE_URL = os.getenv("DATABASE_URL", "")
REDIS_URL = os.getenv("REDIS_URL", "")
ENTRA_TENANT_ID = os.getenv("ENTRA_TENANT_ID", "common")
ENTRA_CLIENT_ID = os.getenv("ENTRA_CLIENT_ID", "")
ENTRA_REDIRECT_URI = os.getenv("ENTRA_REDIRECT_URI", "http://127.0.0.1:8000/api/auth/oidc/callback")
SENTRY_DSN = os.getenv("SENTRY_DSN", "")
AUDIT_ARCHIVE_DIR = Path(os.getenv("AUDIT_ARCHIVE_DIR", STATE / "audit_archive"))
AUDIT_ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)

if (KEY and not LLM.startswith("https://")) or (
    not DEMO and TARGET and not TARGET.startswith("https://")
):
    raise RuntimeError("HTTPS endpoints required")
if not DEMO and not TARGET.startswith("https://"):
    raise RuntimeError("HTTPS endpoints required")
