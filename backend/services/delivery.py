import json
import secrets

import httpx
from sqlalchemy import select

from core import config
from core.security import signature
from models.database import Config, CrmSyncLog, Ticket, VoiceSession, audit, db, now
from rag.index import retrieve


def mock(provider, body):
    fields = {
        "Salesforce": "CaseComment",
        "Zendesk": "ticket",
        "Freshdesk": "conversation",
    }
    return {
        "provider": provider,
        "mock": True,
        "receipt": "mock-" + secrets.token_hex(6),
        fields.get(provider, "payload"): body,
    }


def deliver(tid):
    with db(True) as s:
        t = s.get(Ticket, tid)
        if not t or t.status != "Queued":
            return
        cfg = s.get(Config, 1)
        if t.automatic:
            match = retrieve(
                s,
                t.text,
                t.decision["language"],
                tenant_id=t.tenant_id or 1,
                mode=getattr(cfg, "rag_mode", "hybrid_rerank") or "hybrid_rerank",
            )
            if (
                not cfg.auto
                or not match
                or match["conflict"]
                or not match["exact"]
                or match["score"] < cfg.threshold
                or match["doc"] != t.decision["citation"]["doc"]
                or t.reply != match["answer"]
            ):
                t.status = "Escalated"
                t.automatic = False
                t.version += 1
                audit(s, "agent", "held before send", tenant_id=t.tenant_id or 1, ticket=tid)
                return
        provider = cfg.connector
        key = f"ops-{tid}-{t.version}"
        payload = {
            "idempotency_key": key,
            "external_id": t.external,
            "tenant_id": t.tenant_id,
            "provider": provider,
            "channel": t.channel,
            "reply": t.reply,
            "notes": t.decision,
            "action": "log" if t.channel == "Call" else "reply_and_resolve",
        }
        t.status = "Sending"
        t.sent_at = now()
        audit(s, "worker", "dispatch", tenant_id=t.tenant_id or 1, ticket=tid, key=key)
    receipt = None
    status_code = 200
    response_obj = {}
    if config.DEMO:
        sim = mock(provider, payload)
        receipt = sim["receipt"]
        response_obj = sim
    else:
        try:
            body = json.dumps(payload, ensure_ascii=False).encode()
            ts = str(now())
            r = httpx.post(
                config.TARGET,
                content=body,
                timeout=10,
                headers={
                    "Content-Type": "application/json",
                    "X-Timestamp": ts,
                    "X-Signature": signature(ts, body),
                    "Idempotency-Key": key,
                },
            )
            status_code = (
                r.status_code
                if isinstance(getattr(r, "status_code", None), int)
                else 200
            )
            r.raise_for_status()
            data = r.json()
            response_obj = data
            if (
                data["confirmed"] is True
                and data["idempotency_key"] == key
                and isinstance(data["receipt"], str)
                and data["receipt"].strip()
            ):
                receipt = data["receipt"][:120]
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            status_code = 502
            response_obj = {"error": str(exc)}
    with db(True) as s:
        t = s.get(Ticket, tid)
        if t.status != "Sending":
            return
        t.version += 1
        t.receipt = receipt
        t.status = "Resolved" if receipt else "Reconcile"
        if receipt:
            t.closed = now()
            if t.channel == "Call":
                voice = s.scalar(select(VoiceSession).where(VoiceSession.ticket_id == tid))
                if voice:
                    voice.crm_synced = True
        s.add(
            CrmSyncLog(
                tenant_id=t.tenant_id or 1,
                provider=provider,
                direction="outbound",
                ticket_id=tid,
                external_id=t.external,
                status_code=status_code,
                ok=bool(receipt),
                payload=payload,
                response=response_obj,
                created=now(),
            )
        )
        audit(s, "worker", t.status, tenant_id=t.tenant_id or 1, ticket=tid, receipt=receipt)


def recover():
    with db(True) as s:
        for t in s.scalars(
            select(Ticket).where(
                Ticket.status == "Sending", Ticket.sent_at < now() - 120
            )
        ):
            t.status = "Reconcile"
            t.version += 1
            audit(s, "worker", "uncertain dispatch", tenant_id=t.tenant_id or 1, ticket=t.id)
        ids = list(
            s.scalars(
                select(Ticket.id)
                .where(Ticket.status == "Queued")
                .order_by(Ticket.due)
                .limit(20)
            )
        )
    for tid in ids:
        deliver(tid)
