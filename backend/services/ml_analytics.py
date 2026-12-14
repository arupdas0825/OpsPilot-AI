import datetime as dt
import math
from collections import Counter

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier, GradientBoostingRegressor
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sqlalchemy import select

from models.database import Ticket, User, now


def _build_synthetic_history(seed: int = 42) -> pd.DataFrame:
    """Build 14 days x 24 hours historical operational series for time-series forecasting."""
    rng = np.random.default_rng(seed)
    rows = []
    base = dt.datetime.now() - dt.timedelta(days=14)
    for d in range(14):
        for h in range(24):
            ts = base + dt.timedelta(days=d, hours=h)
            dow = ts.weekday()
            # Realistic IST BPO diurnal curve peaking 10am-8pm, lower weekends
            diurnal = 28 + 52 * math.exp(-((h - 14) ** 2) / 22.0) + 18 * math.exp(-((h - 19) ** 2) / 10.0)
            weekend_factor = 0.72 if dow >= 5 else 1.0
            vol = max(8, int(diurnal * weekend_factor + rng.normal(0, 5)))
            sla_breach_rate = min(0.45, max(0.02, 0.04 + 0.0025 * max(0, vol - 45) + rng.normal(0, 0.015)))
            rows.append(
                {
                    "hour": h,
                    "dow": dow,
                    "is_weekend": 1 if dow >= 5 else 0,
                    "sin_h": math.sin(2 * math.pi * h / 24.0),
                    "cos_h": math.cos(2 * math.pi * h / 24.0),
                    "volume": vol,
                    "breach_rate": sla_breach_rate,
                }
            )
    return pd.DataFrame(rows)


def _train_ticket_risk_models(tickets: list[Ticket]):
    """Train real GradientBoosting models for SLA breach and escalation probability."""
    rng = np.random.default_rng(101)
    X_rows = []
    y_breach = []
    y_esc = []

    # Combine synthetic calibrated baseline with live stored tickets
    for _ in range(180):
        sentiment_num = int(rng.choice([-1, 0, 1], p=[0.22, 0.58, 0.20]))
        ch_num = int(rng.integers(0, 4))  # 0 Chat, 1 Email, 2 Ticket, 3 Call
        text_len = int(rng.integers(15, 650))
        has_urgent = int(rng.random() < 0.18)
        sim_score = float(rng.uniform(25, 100))
        elapsed_ratio = float(rng.uniform(0.05, 1.35))
        breach = 1 if (elapsed_ratio > 0.85 or (sentiment_num == -1 and has_urgent and elapsed_ratio > 0.6)) else 0
        esc = 1 if (sentiment_num == -1 or sim_score < 72 or ch_num == 3) else 0
        X_rows.append([sentiment_num, ch_num, text_len, has_urgent, sim_score, elapsed_ratio])
        y_breach.append(breach)
        y_esc.append(esc)

    ch_map = {"Chat": 0, "Email": 1, "Ticket": 2, "Call": 3}
    ts_now = now()
    for t in tickets:
        dec = t.decision or {}
        s_num = int(dec.get("score", 0))
        c_num = ch_map.get(t.channel, 0)
        t_len = len(t.text or "")
        urg = 1 if dec.get("priority") in ("High", "Critical") else 0
        sim = float((dec.get("citation") or {}).get("score", 40))
        total_win = max(60, (t.due or ts_now + 600) - (t.created or ts_now))
        elapsed = ((t.closed or ts_now) - (t.created or ts_now)) / total_win
        breach = 1 if (t.closed or ts_now) > (t.due or ts_now) else 0
        esc = 1 if t.status == "Escalated" else 0
        X_rows.append([s_num, c_num, t_len, urg, sim, elapsed])
        y_breach.append(breach)
        y_esc.append(esc)

    X = np.array(X_rows, dtype=float)
    breach_clf = GradientBoostingClassifier(n_estimators=40, max_depth=3, random_state=42)
    breach_clf.fit(X, y_breach)
    esc_clf = GradientBoostingClassifier(n_estimators=40, max_depth=3, random_state=42)
    esc_clf.fit(X, y_esc)
    return breach_clf, esc_clf


def compute_predictive_intelligence(s, tenant_id: int = 1) -> dict:
    """Run ML volume forecasting, SLA breach/escalation scoring, CSAT risk, staffing, and repeat complaint detection."""
    tickets = list(
        s.scalars(
            select(Ticket)
            .where(Ticket.tenant_id == tenant_id)
            .order_by(Ticket.id.desc())
            .limit(200)
        )
    )
    users = list(s.scalars(select(User).where(User.tenant_id == tenant_id)))

    # 1. Time-series volume & peak-hour forecasting via GradientBoostingRegressor
    hist = _build_synthetic_history()
    feats = ["hour", "dow", "is_weekend", "sin_h", "cos_h"]
    vol_model = GradientBoostingRegressor(n_estimators=60, max_depth=3, random_state=42)
    vol_model.fit(hist[feats], hist["volume"])

    # Scale forecast slightly by current live ticket velocity
    scale = max(1.0, len(tickets) / 12.0) if tickets else 1.0
    now_dt = dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30)))
    forecast_24h = []
    for offset in range(24):
        target = now_dt + dt.timedelta(hours=offset)
        h = target.hour
        dow = target.weekday()
        row = pd.DataFrame(
            [
                {
                    "hour": h,
                    "dow": dow,
                    "is_weekend": 1 if dow >= 5 else 0,
                    "sin_h": math.sin(2 * math.pi * h / 24.0),
                    "cos_h": math.cos(2 * math.pi * h / 24.0),
                }
            ]
        )
        pred_vol = max(5, round(float(vol_model.predict(row)[0]) * min(scale, 2.5)))
        # Erlang-C style staffing estimation assuming 6 min AHT, 85% auto rate on routine 70%
        residual_human_calls = pred_vol * (1.0 - 0.70 * 0.85)
        agents_needed = max(2, math.ceil((residual_human_calls * (6.0 / 60.0)) / 0.80) + 1)
        forecast_24h.append(
            {
                "hour_label": target.strftime("%H:00"),
                "predicted_volume": pred_vol,
                "required_agents": agents_needed,
                "is_peak": pred_vol >= 60,
            }
        )

    peak_hours = [x for x in forecast_24h if x["is_peak"]][:5]

    # 2. Per-ticket SLA breach, escalation probability & CSAT risk
    breach_clf, esc_clf = _train_ticket_risk_models(tickets)
    ch_map = {"Chat": 0, "Email": 1, "Ticket": 2, "Call": 3}
    ts_now = now()
    ticket_risks = []
    csat_at_risk = 0

    for t in tickets[:30]:
        dec = t.decision or {}
        s_num = int(dec.get("score", 0))
        c_num = ch_map.get(t.channel, 0)
        t_len = len(t.text or "")
        urg = 1 if dec.get("priority") in ("High", "Critical") else 0
        sim = float((dec.get("citation") or {}).get("score", 40))
        total_win = max(60, (t.due or ts_now + 600) - (t.created or ts_now))
        elapsed = ((t.closed or ts_now) - (t.created or ts_now)) / total_win
        x_vec = np.array([[s_num, c_num, t_len, urg, sim, elapsed]], dtype=float)
        p_breach = round(float(breach_clf.predict_proba(x_vec)[0][1]) * 100, 1)
        p_esc = round(float(esc_clf.predict_proba(x_vec)[0][1]) * 100, 1)
        csat_risk = round(min(99.0, max(5.0, (1 - s_num) * 28 + p_esc * 0.45)), 1)
        if csat_risk >= 55:
            csat_at_risk += 1
        t.predicted_breach = p_breach
        t.predicted_escalation = p_esc
        if not t.closed or p_breach >= 45 or p_esc >= 50:
            ticket_risks.append(
                {
                    "ticket_id": t.id,
                    "intent": dec.get("intent", "Needs triage"),
                    "channel": t.channel,
                    "status": t.status,
                    "sla_breach_prob": p_breach,
                    "escalation_prob": p_esc,
                    "csat_risk_prob": csat_risk,
                }
            )

    # 3. Repeat complaint detection via TF-IDF cosine similarity clustering
    repeat_clusters = []
    if len(tickets) >= 3:
        texts = [t.text or "" for t in tickets[:80]]
        vec = TfidfVectorizer(stop_words="english", max_features=300)
        try:
            mat = vec.fit_transform(texts)
            sim_mat = cosine_similarity(mat)
            seen = set()
            for i in range(len(tickets[:80])):
                if i in seen:
                    continue
                group = [j for j in range(len(tickets[:80])) if sim_mat[i, j] >= 0.48]
                if len(group) >= 2:
                    for j in group:
                        seen.add(j)
                    intent_counts = Counter(
                        (tickets[j].decision or {}).get("intent", "General") for j in group
                    )
                    top_topic = intent_counts.most_common(1)[0][0]
                    repeat_clusters.append(
                        {
                            "cluster_topic": top_topic,
                            "occurrences": len(group),
                            "sample_text": tickets[i].text[:120],
                            "channels": sorted({tickets[j].channel for j in group}),
                        }
                    )
        except ValueError:
            pass

    active_staff = sum(1 for u in users if u.shift)
    recommended_now = forecast_24h[0]["required_agents"] if forecast_24h else 4

    return {
        "models": {
            "volume_forecaster": "scikit-learn GradientBoostingRegressor (14d diurnal+calendar features)",
            "sla_breach_classifier": "scikit-learn GradientBoostingClassifier",
            "escalation_classifier": "scikit-learn GradientBoostingClassifier",
            "repeat_detector": "TF-IDF Cosine Similarity Clustering",
        },
        "summary": {
            "next_hour_volume": forecast_24h[0]["predicted_volume"] if forecast_24h else 0,
            "peak_hours_count": len(peak_hours),
            "csat_at_risk_cases": csat_at_risk,
            "active_staff": active_staff,
            "recommended_staff_now": recommended_now,
            "staffing_gap": max(0, recommended_now - active_staff),
            "repeat_clusters_count": len(repeat_clusters),
        },
        "forecast_24h": forecast_24h,
        "peak_hours": peak_hours,
        "ticket_risks": sorted(ticket_risks, key=lambda x: x["sla_breach_prob"], reverse=True)[:12],
        "repeat_clusters": sorted(repeat_clusters, key=lambda x: x["occurrences"], reverse=True)[:8],
    }
