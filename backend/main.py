import asyncio
import datetime as dt
import hmac
import json
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager

from api.routes import router
from core import config
from core.security import password
from models.database import (
    Config,
    Customer,
    Order,
    Sop,
    Tenant,
    Token,
    User,
    audit,
    db,
    engine,
    integrity,
    now,
    schema,
)
from services.agent import ingest, notes
from services.delivery import recover
from services.integrations import ensure_connectors
from services.reports import day, eod


def init():
    schema()
    with db(True) as s:
        # Ensure multi-tenant organizations exist
        for tid, slug, name in [
            (1, "startek-kolkata", "Startek Kolkata · Sector V"),
            (2, "startek-bengaluru", "Startek Bengaluru · Agentic CX"),
        ]:
            if not s.get(Tenant, tid):
                s.add(Tenant(id=tid, slug=slug, name=name, region="ap-south-1", plan="Enterprise", created=now()))
        s.flush()

        cfg = s.get(Config, 1)
        if cfg and cfg.demo != config.DEMO:
            raise RuntimeError("Use a fresh volume when switching environments")
        if not integrity(s):
            raise RuntimeError("Audit chain invalid")

        user_specs = [
            ("manager", "manager", config.MANAGER, 1, ["Operations", "Escalation", "QA", "Voice"], ["en", "hi", "bn"]),
            ("executive", "executive", config.EXEC, 1, ["Chat", "Email", "Voice", "Ticket"], ["en", "hi", "bn"]),
            ("supervisor", "supervisor", config.SUPERVISOR, 1, ["QA", "Training", "Escalation"], ["en", "hi", "bn"]),
            ("auditor", "auditor", config.AUDITOR, 1, ["Compliance", "Audit", "Security"], ["en"]),
        ]
        for name, role, pw, tenant_id, skills, langs in user_specs:
            user = s.get(User, name)
            if not user:
                s.add(
                    User(
                        name=name,
                        role=role,
                        password=password(pw),
                        tenant_id=tenant_id,
                        email=f"{name}@opspilot.local",
                        skills=skills,
                        languages=langs,
                    )
                )
            elif name in ("manager", "executive") and not hmac.compare_digest(
                password(pw, user.password.split(":")[0]), user.password
            ):
                from sqlalchemy import delete

                user.password = password(pw)
                s.execute(delete(Token).where(Token.name == name))
                audit(s, name, "credentials rotated")

        ensure_connectors(s, 1)
        ensure_connectors(s, 2)

        if config.DEMO and not s.query(Order).first():
            c1 = Customer(
                tenant_id=1,
                code="CUST-1001",
                name="Ananya Sen",
                tier="Gold",
                phone_masked="+91-98XXX-XX210",
                email_masked="a***@example.org",
                preferred_lang="bn",
                created=now(),
            )
            c2 = Customer(
                tenant_id=1,
                code="CUST-1002",
                name="Rohit Sharma",
                tier="Standard",
                phone_masked="+91-99XXX-XX412",
                email_masked="r***@example.org",
                preferred_lang="hi",
                created=now(),
            )
            s.add_all([c1, c2])
            s.flush()
            orders = [
                ("45678", c1.id, "Noise ColorFit Pro 5 Smartwatch", 3499, "Delayed in transit", "BlueDart Express", "BD-77890234", "Tomorrow by 6:00 PM IST", "Weather hub delay at Kolkata Sector V hub"),
                ("45679", c1.id, "boAt Airdopes 141 ANC", 1499, "Out for delivery", "Delhivery", "DL-88120311", "Today by 8:00 PM IST", ""),
                ("45680", c2.id, "Logitech MX Master 3S", 8995, "Delivered", "BlueDart Express", "BD-99012345", "Delivered yesterday", ""),
                ("90123", c2.id, "Samsung 25W PD Adapter", 1299, "Payment verification hold", "Ekart", "EK-44210099", "Pending verification", "UPI reconciliation in progress"),
                ("77881", c1.id, "Kindle Paperwhite 16GB", 14999, "Dispatched", "Amazon Logistics", "AMZ-551029", "In 2 days", ""),
            ]
            for code, cid, item, amt, status, carrier, trk, eta, flag in orders:
                s.add(
                    Order(
                        tenant_id=1,
                        order_code=code,
                        customer_id=cid,
                        item=item,
                        amount_inr=amt,
                        status=status,
                        carrier=carrier,
                        tracking_code=trk,
                        eta_text=eta,
                        issue_flag=flag,
                        updated_at=now(),
                    )
                )

        if cfg:
            return

        s.add(
            Config(
                id=1,
                auto=config.DEMO,
                demo=config.DEMO,
                last_report=str(day() - dt.timedelta(days=1)),
                rag_mode="hybrid_rerank",
                voice_enabled=True,
                pii_strict=True,
            )
        )
        audit(s, "system", "initialized", demo=config.DEMO)

        if config.DEMO:

            rules = json.loads((config.ROOT / "data/sample_sops.json").read_text(encoding="utf-8"))
            source_txt = "\n\n".join(r["answer"] for r in rules)
            s.add(
                Sop(
                    tenant_id=1,
                    title="Customer self-service · Demo 1.0",
                    rules=rules,
                    active=True,
                    source=source_txt,
                    created=now(),
                    version_num=1,
                    page_count=1,
                    page_map=[{"page": 1, "text": source_txt, "chars": len(source_txt), "ocr": False}],
                )
            )
            # Second tenant isolated SOP for multi-tenant verification
            s.add(
                Sop(
                    tenant_id=2,
                    title="Bengaluru Enterprise FAQ · 1.0",
                    rules=[
                        {
                            "intent": "Enterprise SLA",
                            "language": "en",
                            "questions": ["What is our enterprise SLA?"],
                            "answer": "Enterprise Tier-1 incidents receive a 15-minute response SLA and 24x7 escalation coverage.",
                        }
                    ],
                    active=True,
                    source="Enterprise Tier-1 incidents receive a 15-minute response SLA and 24x7 escalation coverage.",
                    created=now(),
                    version_num=1,
                    page_count=1,
                    page_map=[{"page": 1, "text": "Enterprise Tier-1 incidents receive a 15-minute response SLA and 24x7 escalation coverage.", "chars": 89, "ocr": False}],
                )
            )
            s.flush()
            examples = [
                ("Chat", "How do I reset my password?"),
                ("Email", "Where can I get my invoice?"),
                ("Ticket", "Can I change my delivery address?"),
                ("Chat", "আমার অর্ডার কীভাবে ট্র্যাক করব?"),
                ("Email", "My order is late. This is unacceptable!"),
                (
                    "Call",
                    "Customer: My payment failed.\nAgent: I will check the payment record and call back.",
                ),
                ("Chat", "पासवर्ड भूल गया"),
                ("Ticket", "What are your support hours?"),
                ("Email", "I am angry. How do I download my invoice?"),
                ("Chat", "How do I track my order?"),
            ]
            for i, (channel, text) in enumerate(examples):
                t = ingest(
                    s,
                    "seed-" + str(i),
                    channel,
                    text,
                    notes(text),
                    now() - ((10 - i) * 92),
                    tenant_id=1,
                )
                if t.automatic:
                    t.closed = t.created + 12 + i
                    t.status = "Resolved"
                    t.receipt = "mock-seed-" + str(i)
                    audit(s, "worker", "simulated delivery", tenant_id=1, ticket=t.id)


async def worker():
    while True:
        try:
            await asyncio.to_thread(eod)
            await asyncio.to_thread(recover)
        except Exception:
            logging.exception("Worker failed")
        await asyncio.sleep(10)


@asynccontextmanager
async def lifespan(app):
    init()
    task = asyncio.create_task(worker())
    try:
        yield
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        engine.dispose()


app = FastAPI(
    title="OpsPilot AI — Enterprise CX Automation Platform",
    version="2.0.0",
    lifespan=lifespan,
    docs_url="/docs" if config.DEMO else None,
    redoc_url=None,
    openapi_url="/openapi.json" if config.DEMO else None,
)


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return JSONResponse(
        {
            "detail": "Invalid fields: "
            + ", ".join(str(e["loc"][-1]) for e in exc.errors() if e["loc"])
        },
        422,
    )


@app.middleware("http")
async def headers(request: Request, call_next):
    if request.method in ["POST", "PUT"]:
        n = request.headers.get("content-length", "")
        if not n.isdecimal() or int(n) > (
            5200000 if request.url.path == "/api/sops" else 256000
        ):
            return JSONResponse(
                {"detail": "Request too large or missing content length"}, 413
            )
    r = await call_next(request)
    r.headers.update(
        {
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Referrer-Policy": "no-referrer",
            "Cache-Control": "no-store",
            "Content-Security-Policy": "default-src 'self'; connect-src 'self' ws: wss:; object-src 'none'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'",
        }
    )
    return r


app.include_router(router)
dist = config.ROOT / "frontend/dist"
if dist.exists():
    app.mount("/", StaticFiles(directory=dist, html=True), name="ui")
