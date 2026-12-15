import csv, io, datetime as dt
from sqlalchemy import select, or_
from models.database import Config, Tenant, Ticket, Audit, now, audit, db
from core.config import STATE

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))


def day():
    return dt.datetime.now(IST).date()


def report(s, date, tenant_id=1):
    start = int(dt.datetime.combine(date, dt.time(), tzinfo=IST).timestamp())
    end = start + 86400
    tickets = list(
        s.scalars(
            select(Ticket).where(
                Ticket.tenant_id == tenant_id,
                Ticket.created < end,
                or_(Ticket.closed.is_(None), Ticket.closed >= start),
            )
        )
    )
    stream = io.StringIO()
    w = csv.writer(stream)
    w.writerow(
        [
            "Date IST",
            "Received",
            "Completed",
            "Auto completed",
            "Open at cutoff",
            "Due",
            "On time",
            "Missed SLA among due",
        ]
    )
    cutoff = min(now(), end - 1)
    closed = {x for x in tickets if x.closed and x.closed <= cutoff}
    due = list(
        s.scalars(select(Ticket).where(Ticket.tenant_id == tenant_id, Ticket.due >= start, Ticket.due <= cutoff))
    )
    met = sum(bool(x.closed and x.closed <= x.due) for x in due)
    w.writerow(
        [
            date,
            sum(t.created >= start for t in tickets),
            len(closed),
            sum(t.automatic for t in closed),
            len(tickets) - len(closed),
            len(due),
            met,
            len(due) - met,
        ]
    )
    w.writerow([])
    w.writerow(
        [
            "Ticket",
            "Channel",
            "Created IST",
            "Due IST",
            "Completed IST",
            "SLA",
            "Automation",
            "Sentiment",
            "Owner",
        ]
    )

    def stamp(ts):
        return dt.datetime.fromtimestamp(ts, IST).isoformat() if ts else ""

    for t in tickets:
        finish = t.closed if t in closed else None
        w.writerow(
            [
                t.id,
                t.channel,
                stamp(t.created),
                stamp(t.due),
                stamp(finish),
                "Late" if (finish or cutoff) > t.due else "Met" if finish else "Open",
                t.automatic,
                t.decision["sentiment"],
                t.owner,
            ]
        )
    w.writerow([])
    w.writerow(["Shift event IST", "User", "Action"])
    for a in s.scalars(
        select(Audit).where(
            Audit.tenant_id == tenant_id,
            Audit.ts >= start,
            Audit.ts < end,
            Audit.action.in_(["shift start", "shift end"]),
        )
    ):
        w.writerow([stamp(a.ts), a.actor, a.action])
    return stream.getvalue()


def eod():
    today = day()
    with db(True) as s:
        cfg = s.get(Config, 1)
        date = dt.date.fromisoformat(cfg.last_report) + dt.timedelta(days=1)
        while date < today:
            for tid in s.scalars(select(Tenant.id)):
                path = STATE / (f"{date}.csv" if tid == 1 else f"{date}-{tid}.csv")
                tmp = path.with_suffix(".tmp")
                tmp.write_text(report(s, date, tid), encoding="utf-8-sig")
                tmp.replace(path)
                audit(s, "scheduler", "EOD generated", tenant_id=tid, date=str(date))
            cfg.last_report = str(date)
            date += dt.timedelta(days=1)
