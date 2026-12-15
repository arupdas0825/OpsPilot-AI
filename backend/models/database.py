import hmac
import secrets
import json
import time
from contextlib import contextmanager

from sqlalchemy import (
    Boolean,
    Column,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    create_engine,
    event,
    select,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Session

from core.config import AUDIT, AUDIT_ARCHIVE_DIR, DATABASE_URL, STATE

IS_SQLITE = not DATABASE_URL.startswith("postgresql")
engine = (
    create_engine(
        "sqlite:///" + str(STATE / "ops.db"),
        connect_args={"check_same_thread": False, "timeout": 15},
    )
    if IS_SQLITE
    else create_engine(DATABASE_URL, pool_pre_ping=True, pool_size=10, max_overflow=20)
)

if IS_SQLITE:

    @event.listens_for(engine, "connect")
    def pragmas(conn, _):
        conn.execute("PRAGMA busy_timeout=15000")
        conn.execute("PRAGMA foreign_keys=ON")


class Base(DeclarativeBase):
    pass


class Tenant(Base):
    __tablename__ = "tenants"
    id = Column(Integer, primary_key=True)
    slug = Column(String, unique=True, nullable=False)
    name = Column(String, nullable=False)
    region = Column(String, default="ap-south-1")
    plan = Column(String, default="Enterprise")
    active = Column(Boolean, default=True)
    created = Column(Integer, default=0)


class User(Base):
    __tablename__ = "users"
    name = Column(String, primary_key=True)
    role = Column(String, nullable=False)
    password = Column(String, nullable=False)
    tenant_id = Column(Integer, ForeignKey("tenants.id"), default=1)
    email = Column(String, default="")
    mfa_enabled = Column(Boolean, default=False)
    mfa_secret = Column(String, default="")
    oidc_sub = Column(String, default="")
    skills = Column(JSON, default=list)
    languages = Column(JSON, default=lambda: ["en", "hi", "bn"])
    seen = Column(Integer, default=0)
    shift = Column(Integer, default=0)


class Token(Base):
    __tablename__ = "sessions"
    key = Column(String, primary_key=True)
    name = Column(String)
    tenant_id = Column(Integer, default=1)
    mfa_verified = Column(Boolean, default=True)
    expires = Column(Integer)


class Config(Base):
    __tablename__ = "settings"
    id = Column(Integer, primary_key=True)
    auto = Column(Boolean, default=False)
    threshold = Column(Integer, default=82)
    minutes = Column(Integer, default=30)
    connector = Column(String, default="Zendesk")
    demo = Column(Boolean)
    last_report = Column(String)
    rag_mode = Column(String, default="hybrid_rerank")
    voice_enabled = Column(Boolean, default=True)
    pii_strict = Column(Boolean, default=True)


class Sop(Base):
    __tablename__ = "sops"
    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, default=1)
    title = Column(String)
    source = Column(Text)
    rules = Column(JSON)
    active = Column(Boolean, default=False)
    created = Column(Integer)
    version_num = Column(Integer, default=1)
    parent_id = Column(Integer, nullable=True)
    effective_from = Column(Integer, default=0)
    expires_at = Column(Integer, nullable=True)
    page_count = Column(Integer, default=1)
    ocr_used = Column(Boolean, default=False)
    page_map = Column(JSON, default=list)


class Customer(Base):
    __tablename__ = "customers"
    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, default=1)
    code = Column(String, unique=True)
    name = Column(String)
    tier = Column(String, default="Standard")
    phone_masked = Column(String, default="")
    email_masked = Column(String, default="")
    preferred_lang = Column(String, default="en")
    created = Column(Integer, default=0)


class Order(Base):
    __tablename__ = "orders"
    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, default=1)
    order_code = Column(String, unique=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id"))
    item = Column(String)
    amount_inr = Column(Integer, default=0)
    status = Column(String)
    carrier = Column(String)
    tracking_code = Column(String)
    eta_text = Column(String)
    issue_flag = Column(String, default="")
    updated_at = Column(Integer, default=0)


class Ticket(Base):
    __tablename__ = "tickets"
    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, default=1)
    external = Column(String, unique=True)
    channel = Column(String)
    text = Column(Text)
    created = Column(Integer)
    due = Column(Integer)
    status = Column(String)
    owner = Column(String)
    decision = Column(JSON)
    reply = Column(Text)
    closed = Column(Integer)
    version = Column(Integer, default=1)
    receipt = Column(String)
    automatic = Column(Boolean, default=False)
    sent_at = Column(Integer)
    order_code = Column(String, nullable=True)
    agent_trace = Column(JSON, default=list)
    qa_score = Column(Integer, nullable=True)
    predicted_breach = Column(Float, default=0.0)
    predicted_escalation = Column(Float, default=0.0)
    repeat_cluster = Column(String, default="")


class VoiceSession(Base):
    __tablename__ = "voice_sessions"
    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, default=1)
    ticket_id = Column(Integer, nullable=True)
    caller_ref = Column(String)
    language = Column(String, default="en")
    status = Column(String, default="active")
    transcript = Column(JSON, default=list)
    noise_reduction = Column(Boolean, default=True)
    barge_in_count = Column(Integer, default=0)
    verified_order = Column(String, default="")
    transferred_to = Column(String, default="")
    duration_sec = Column(Integer, default=0)
    crm_synced = Column(Boolean, default=False)
    created = Column(Integer, default=0)
    ended_at = Column(Integer, nullable=True)


class QaReview(Base):
    __tablename__ = "qa_reviews"
    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, default=1)
    ticket_id = Column(Integer, nullable=True)
    voice_session_id = Column(Integer, nullable=True)
    agent_name = Column(String, default="OpsPilot AI")
    communication = Column(Integer)
    empathy = Column(Integer)
    sop_adherence = Column(Integer)
    resolution_accuracy = Column(Integer)
    customer_handling = Column(Integer)
    overall_score = Column(Integer)
    findings = Column(JSON, default=list)
    missed_sops = Column(JSON, default=list)
    better_response = Column(Text, default="")
    training_topic = Column(String, default="")
    needs_review = Column(Boolean, default=False)
    supervisor_status = Column(String, default="Pending")
    supervisor_note = Column(Text, default="")
    reviewed_by = Column(String, default="")
    created = Column(Integer, default=0)
    reviewed_at = Column(Integer, nullable=True)


class CrmConnector(Base):
    __tablename__ = "crm_connectors"
    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, default=1)
    provider = Column(String, nullable=False)
    category = Column(String, default="CRM")
    mode = Column(String, default="sandbox")
    base_url = Column(String, default="")
    account_label = Column(String, default="")
    secret_enc = Column(Text, default="")
    enabled = Column(Boolean, default=True)
    last_status = Column(String, default="Ready")
    last_checked = Column(Integer, default=0)
    created = Column(Integer, default=0)


class CrmSyncLog(Base):
    __tablename__ = "crm_sync_logs"
    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, default=1)
    provider = Column(String)
    direction = Column(String, default="outbound")
    ticket_id = Column(Integer, nullable=True)
    external_id = Column(String, default="")
    status_code = Column(Integer, default=200)
    ok = Column(Boolean, default=True)
    payload = Column(JSON, default=dict)
    response = Column(JSON, default=dict)
    created = Column(Integer, default=0)


class EvalRun(Base):
    __tablename__ = "eval_runs"
    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, default=1)
    name = Column(String)
    model_profile = Column(String)
    prompt_version = Column(String)
    sample_size = Column(Integer)
    intent_accuracy = Column(Float)
    grounded_accuracy = Column(Float)
    hallucination_rate = Column(Float)
    escalation_recall = Column(Float)
    automation_rate = Column(Float)
    pii_recall = Column(Float)
    latency_p50_ms = Column(Float)
    latency_p95_ms = Column(Float)
    tokens_total = Column(Integer)
    cost_usd = Column(Float)
    passed_targets = Column(Boolean)
    breakdown = Column(JSON, default=dict)
    failures = Column(JSON, default=list)
    created = Column(Integer, default=0)


class TrainingSession(Base):
    __tablename__ = "training_sessions"
    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, default=1)
    trainee = Column(String)
    scenario_id = Column(String)
    scenario_title = Column(String)
    language = Column(String, default="en")
    status = Column(String, default="active")
    patience = Column(Integer, default=70)
    messages = Column(JSON, default=list)
    scorecard = Column(JSON, default=dict)
    feedback = Column(Text, default="")
    supervisor_approved = Column(Boolean, default=False)
    supervisor_note = Column(Text, default="")
    created = Column(Integer, default=0)
    completed_at = Column(Integer, nullable=True)


class Audit(Base):
    __tablename__ = "audit"
    id = Column(Integer, primary_key=True)
    tenant_id = Column(Integer, default=1)
    ts = Column(Integer)
    actor = Column(String)
    action = Column(String)
    detail = Column(JSON)
    prev = Column(String)
    seal = Column(String)


def now():
    return int(time.time())


def asdict(o):
    return {c.name: getattr(o, c.name) for c in o.__table__.columns}


@contextmanager
def db(write=False):
    with Session(engine, expire_on_commit=False) as s:
        if write and IS_SQLITE:
            s.connection().exec_driver_sql("BEGIN IMMEDIATE")
        elif write:
            # Serialize state transitions and the shared audit head across PostgreSQL workers.
            s.execute(text("SELECT pg_advisory_xact_lock(73190615)"))
        yield s
        s.commit()


def seal(prev, ts, actor, action, detail):
    return hmac.new(
        AUDIT.encode(),
        json.dumps([prev, ts, actor, action, detail], sort_keys=True).encode(),
        "sha256",
    ).hexdigest()


def audit(s, actor, action, tenant_id=1, **detail):
    detail = {**detail, "_tenant": tenant_id}
    prev = s.scalar(select(Audit.seal).order_by(Audit.id.desc()).limit(1)) or "genesis"
    ts = now()
    row = Audit(
        tenant_id=tenant_id,
        prev=prev,
        ts=ts,
        actor=actor,
        action=action,
        detail=detail,
        seal=seal(prev, ts, actor, action, detail),
    )
    s.add(row)
    s.flush()
    return row


def export_audit_checkpoint(s, tenant_id=1) -> str:
    """Write a new tenant snapshot without replacing previous exports."""
    rows = [asdict(x) for x in s.scalars(select(Audit).where(Audit.tenant_id == tenant_id).order_by(Audit.id))]
    target = AUDIT_ARCHIVE_DIR / f"audit-{tenant_id}-{now()}-{secrets.token_hex(6)}.jsonl"
    content = "\n".join(json.dumps(r, sort_keys=True) for r in rows) + ("\n" if rows else "")
    with target.open("x", encoding="utf-8") as stream:
        stream.write(content)
    return str(target)


def integrity(s):
    prev = "genesis"
    for row in s.scalars(select(Audit).order_by(Audit.id)):
        if (
            row.prev != prev
            or row.detail.get("_tenant", row.tenant_id) != row.tenant_id
            or seal(prev, row.ts, row.actor, row.action, row.detail) != row.seal
        ):
            return False
        prev = row.seal
    return True


def _migrate_sqlite_columns():
    if not IS_SQLITE:
        return
    migrations = [
        ("users", "tenant_id", "INTEGER DEFAULT 1"),
        ("users", "email", "TEXT DEFAULT ''"),
        ("users", "mfa_enabled", "INTEGER DEFAULT 0"),
        ("users", "mfa_secret", "TEXT DEFAULT ''"),
        ("users", "oidc_sub", "TEXT DEFAULT ''"),
        ("users", "skills", "TEXT DEFAULT '[]'"),
        ("users", "languages", "TEXT DEFAULT '[\"en\",\"hi\",\"bn\"]'"),
        ("sessions", "tenant_id", "INTEGER DEFAULT 1"),
        ("sessions", "mfa_verified", "INTEGER DEFAULT 1"),
        ("settings", "rag_mode", "TEXT DEFAULT 'hybrid_rerank'"),
        ("settings", "voice_enabled", "INTEGER DEFAULT 1"),
        ("settings", "pii_strict", "INTEGER DEFAULT 1"),
        ("sops", "tenant_id", "INTEGER DEFAULT 1"),
        ("sops", "version_num", "INTEGER DEFAULT 1"),
        ("sops", "parent_id", "INTEGER"),
        ("sops", "effective_from", "INTEGER DEFAULT 0"),
        ("sops", "expires_at", "INTEGER"),
        ("sops", "page_count", "INTEGER DEFAULT 1"),
        ("sops", "ocr_used", "INTEGER DEFAULT 0"),
        ("sops", "page_map", "TEXT DEFAULT '[]'"),
        ("tickets", "tenant_id", "INTEGER DEFAULT 1"),
        ("tickets", "order_code", "TEXT"),
        ("tickets", "agent_trace", "TEXT DEFAULT '[]'"),
        ("tickets", "qa_score", "INTEGER"),
        ("tickets", "predicted_breach", "REAL DEFAULT 0.0"),
        ("tickets", "predicted_escalation", "REAL DEFAULT 0.0"),
        ("tickets", "repeat_cluster", "TEXT DEFAULT ''"),
        ("audit", "tenant_id", "INTEGER DEFAULT 1"),
    ]
    with engine.begin() as c:
        for table, col, col_def in migrations:
            cols = {
                row[1]
                for row in c.execute(text(f"PRAGMA table_info({table})")).fetchall()
            }
            if cols and col not in cols:
                c.execute(text(f"ALTER TABLE {table} ADD COLUMN {col} {col_def}"))


def schema():
    Base.metadata.create_all(engine)
    _migrate_sqlite_columns()
    if IS_SQLITE:
        with engine.begin() as c:
            for op in ("UPDATE", "DELETE"):
                c.exec_driver_sql(
                    f"CREATE TRIGGER IF NOT EXISTS prevent_{op} BEFORE {op} ON audit BEGIN SELECT RAISE(ABORT,'append only'); END"
                )

    else:
        with engine.begin() as c:
            c.exec_driver_sql("""
                CREATE OR REPLACE FUNCTION opspilot_audit_guard() RETURNS trigger
                LANGUAGE plpgsql AS $$
                BEGIN
                    RAISE EXCEPTION 'append only' USING ERRCODE = '23000';
                END;
                $$;
            """)
            c.exec_driver_sql("DROP TRIGGER IF EXISTS audit_guard ON audit")
            c.exec_driver_sql("""
                CREATE TRIGGER audit_guard BEFORE UPDATE OR DELETE OR TRUNCATE ON audit
                FOR EACH STATEMENT EXECUTE FUNCTION opspilot_audit_guard()
            """)
