import base64
import json
import secrets
import os
from urllib.parse import urlsplit
from fastapi import HTTPException
from core import config

import httpx
from sqlalchemy import select

from core.security import decrypt_secret, encrypt_secret
from models.database import CrmConnector, CrmSyncLog, audit, now

PROVIDERS = [
    {
        "provider": "Zendesk",
        "category": "CRM",
        "description": "Ticket lifecycle, macros, tags, and agent collision control via Tickets API v2.",
        "endpoint_hint": "https://your-subdomain.zendesk.com/api/v2/tickets.json",
        "auth_type": "Basic (email/token)",
    },
    {
        "provider": "Freshdesk",
        "category": "CRM",
        "description": "Customer support ticket creation, SLA priority sync, and outbound replies.",
        "endpoint_hint": "https://your-domain.freshdesk.com/api/v2/tickets",
        "auth_type": "API Key (Basic)",
    },
    {
        "provider": "Salesforce",
        "category": "CRM",
        "description": "Service Cloud Case & CaseComment synchronization via REST SObject API.",
        "endpoint_hint": "https://your-instance.my.salesforce.com/services/data/v60.0/sobjects/Case",
        "auth_type": "OAuth2 Bearer",
    },
    {
        "provider": "Gmail",
        "category": "Email",
        "description": "Automated email intake & draft/send via Gmail REST API v1.",
        "endpoint_hint": "https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
        "auth_type": "OAuth2 Bearer",
    },
    {
        "provider": "Microsoft Outlook",
        "category": "Email",
        "description": "Corporate M365 mailbox automation via Microsoft Graph sendMail API.",
        "endpoint_hint": "https://graph.microsoft.com/v1.0/me/sendMail",
        "auth_type": "Entra OAuth2 Bearer",
    },
    {
        "provider": "WhatsApp Business",
        "category": "Messaging",
        "description": "Customer messaging via Meta Cloud API v20.0 templates & session replies.",
        "endpoint_hint": "https://graph.facebook.com/v20.0/{phone_number_id}/messages",
        "auth_type": "Bearer Token",
    },
    {
        "provider": "Microsoft Teams",
        "category": "Escalation",
        "description": "Internal executive escalation cards via Teams Incoming Webhook / Graph.",
        "endpoint_hint": "https://outlook.office.com/webhook/...",
        "auth_type": "Webhook URL",
    },
    {
        "provider": "Slack",
        "category": "Alerts",
        "description": "Real-time SLA at-risk & fraud escalation operational alerts.",
        "endpoint_hint": "https://hooks.slack.com/services/...",
        "auth_type": "Webhook / Bot Token",
    },
]


def ensure_connectors(s, tenant_id: int):
    existing = {
        c.provider
        for c in s.scalars(select(CrmConnector).where(CrmConnector.tenant_id == tenant_id))
    }
    for meta in PROVIDERS:
        if meta["provider"] not in existing:
            s.add(
                CrmConnector(
                    tenant_id=tenant_id,
                    provider=meta["provider"],
                    category=meta["category"],
                    mode="sandbox",
                    base_url="",
                    account_label="",
                    secret_enc="",
                    enabled=meta["provider"] in ("Zendesk", "Freshdesk", "Salesforce", "Slack"),
                    last_status="Sandbox Ready",
                    last_checked=now(),
                    created=now(),
                )
            )
    s.flush()


def list_connectors(s, tenant_id: int) -> list[dict]:
    ensure_connectors(s, tenant_id)
    rows = list(
        s.scalars(
            select(CrmConnector)
            .where(CrmConnector.tenant_id == tenant_id)
            .order_by(CrmConnector.id)
        )
    )
    meta_map = {m["provider"]: m for m in PROVIDERS}
    out = []
    for r in rows:
        meta = meta_map.get(r.provider, {})
        out.append(
            {
                "id": r.id,
                "provider": r.provider,
                "category": r.category,
                "mode": r.mode,
                "base_url": r.base_url,
                "account_label": r.account_label,
                "has_secret": bool(r.secret_enc),
                "enabled": r.enabled,
                "last_status": r.last_status,
                "last_checked": r.last_checked,
                "description": meta.get("description", ""),
                "endpoint_hint": meta.get("endpoint_hint", ""),
                "auth_type": meta.get("auth_type", "Token"),
            }
        )
    return out


def validate_live(url):
    try:
        parsed = urlsplit(url)
        hosts = {h.strip().lower() for h in os.getenv("CONNECTOR_HOSTS", "").split(",") if h.strip()}
        if (config.DEMO or parsed.scheme != "https" or parsed.hostname not in hosts
                or parsed.username is not None or parsed.port not in (443, None)
                or parsed.fragment or chr(92) in url):
            raise ValueError
    except ValueError:
        raise ValueError("Live mode requires DEMO=false and an approved HTTPS host in CONNECTOR_HOSTS")


def configure_connector(
    s,
    tenant_id: int,
    provider: str,
    mode: str,
    base_url: str,
    account_label: str,
    secret_token: str,
    enabled: bool,
    actor: str,
) -> dict:
    ensure_connectors(s, tenant_id)
    row = s.scalar(
        select(CrmConnector).where(
            CrmConnector.tenant_id == tenant_id, CrmConnector.provider == provider
        )
    )
    if not row:
        raise ValueError("Unknown provider")
    if mode == "live":
        validate_live(base_url)
    if row.base_url != base_url or row.account_label != account_label:
        row.secret_enc = ""
    row.mode = mode
    row.base_url = base_url.strip()
    row.account_label = account_label.strip()
    if secret_token.strip():
        row.secret_enc = encrypt_secret(secret_token.strip())
    row.enabled = enabled
    row.last_status = "Configured (" + mode + ")"
    row.last_checked = now()
    audit(s, actor, "connector configured", tenant_id=tenant_id, provider=provider, mode=mode)
    return {"ok": True, "provider": provider, "mode": mode, "has_secret": bool(row.secret_enc)}


def _build_provider_payload(provider: str, subject: str, body: str, priority: str = "normal") -> dict:
    if provider == "Zendesk":
        return {"ticket": {"subject": subject, "comment": {"body": body}, "priority": priority.lower(), "tags": ["opspilot-ai"]}}
    if provider == "Freshdesk":
        return {"subject": subject, "description": body, "status": 2, "priority": 2, "tags": ["opspilot-ai"]}
    if provider == "Salesforce":
        return {"Subject": subject, "Description": body, "Origin": "OpsPilot AI", "Priority": priority.title()}
    if provider == "Slack":
        return {"text": f"*OpsPilot AI Alert* — {subject}\n{body}"}
    if provider == "Microsoft Teams":
        return {"@type": "MessageCard", "summary": subject, "title": subject, "text": body}
    if provider == "WhatsApp Business":
        return {"messaging_product": "whatsapp", "type": "text", "text": {"body": f"{subject}: {body}"}}
    return {"subject": subject, "body": body, "source": "OpsPilot AI"}


def dispatch_connector_sync(
    s,
    tenant_id: int,
    provider: str,
    subject: str,
    body: str,
    ticket_id: int | None = None,
    external_id: str = "",
    actor: str = "system",
) -> dict:
    """Execute genuine HTTP dispatch when mode=live & HTTPS URL is configured, or deterministic local CRM sandbox persistence."""
    ensure_connectors(s, tenant_id)
    conn = s.scalar(
        select(CrmConnector).where(
            CrmConnector.tenant_id == tenant_id, CrmConnector.provider == provider
        )
    )
    if not conn:
        raise HTTPException(404, "Unknown connector")
    if not conn.enabled:
        raise HTTPException(409, "Enable and save the connector first")
    if conn.mode == "live":
        try:
            validate_live(conn.base_url)
        except ValueError as exc:
            raise HTTPException(422, str(exc))
    payload = _build_provider_payload(provider, subject, body)
    ts = now()
    status_code = 200
    ok = True
    response_data: dict

    if conn and conn.mode == "live" and conn.base_url.startswith("https://"):
        token = decrypt_secret(conn.secret_enc)
        if conn.secret_enc and not token:
            raise HTTPException(409, "Reconfigure connector credentials")
        headers = {"Content-Type": "application/json"}
        if provider in ("Zendesk", "Freshdesk") and token:
            raw_auth = f"{conn.account_label}/token:{token}" if provider == "Zendesk" else f"{token}:X"
            headers["Authorization"] = "Basic " + base64.b64encode(raw_auth.encode()).decode()
        elif token:
            headers["Authorization"] = f"Bearer {token}"
        try:
            r = httpx.post(conn.base_url, json=payload, headers=headers, timeout=10)
            status_code = r.status_code
            ok = 200 <= r.status_code < 300
            try:
                response_data = r.json()
            except ValueError:
                response_data = {"text": r.text[:400]}
            conn.last_status = f"HTTP {status_code}" if ok else f"Error HTTP {status_code}"
        except httpx.HTTPError as exc:
            status_code = 502
            ok = False
            response_data = {"error": "Provider unavailable"}
            conn.last_status = "Connection failed"
    else:
        receipt = f"sandbox-{provider.lower().replace(' ', '-')}-{secrets.token_hex(5)}"
        response_data = {
            "sandbox": True,
            "provider": provider,
            "receipt": receipt,
            "accepted_at": ts,
            "payload_echo": payload,
        }
        if conn:
            conn.last_status = "Sandbox OK"

    if conn:
        conn.last_checked = ts

    log = CrmSyncLog(
        tenant_id=tenant_id,
        provider=provider,
        direction="outbound",
        ticket_id=ticket_id,
        external_id=external_id or f"sync-{ts}",
        status_code=status_code,
        ok=ok,
        payload=payload,
        response=response_data,
        created=ts,
    )
    s.add(log)
    audit(s, actor, "crm sync", tenant_id=tenant_id, provider=provider, ok=ok, status_code=status_code)
    return {
        "provider": provider,
        "mode": conn.mode if conn else "sandbox",
        "ok": ok,
        "status_code": status_code,
        "payload": payload,
        "response": response_data,
    }
