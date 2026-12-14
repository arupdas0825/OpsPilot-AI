import re

from models.database import TrainingSession, audit, now

SCENARIOS = [
    {
        "id": "angry_customer",
        "title": "Angry Customer — Repeated Billing Issue",
        "language": "en",
        "difficulty": "High",
        "opening": "This is the third time I've been charged twice! Your support team is useless. Fix this right now!",
        "expected_skills": ["Empathy", "De-escalation", "Billing Verification", "Clear Timeline"],
    },
    {
        "id": "refund_request",
        "title": "Refund Request — Outside Standard Window",
        "language": "en",
        "difficulty": "Medium",
        "opening": "I bought an item 18 days ago and I want a full refund immediately. Don't give me policy excuses.",
        "expected_skills": ["Policy Accuracy", "Alternative Options", "Tone Control"],
    },
    {
        "id": "payment_failure",
        "title": "Payment Failure — Amount Debited via UPI",
        "language": "en",
        "difficulty": "Medium",
        "opening": "My UPI payment failed on checkout, yet ₹2,499 was debited from my bank account!",
        "expected_skills": ["Reassurance", "Transaction ID Check", "Auto-reversal SLA"],
    },
    {
        "id": "delivery_delay",
        "title": "Delivery Delay — Urgent Gift Parcel",
        "language": "en",
        "difficulty": "Medium",
        "opening": "My order #45678 was supposed to arrive yesterday. Today is the birthday! Where is my parcel?",
        "expected_skills": ["Empathy", "Order Lookup", "Carrier Tracking", "Escalation Option"],
    },
    {
        "id": "technical_problem",
        "title": "Technical Problem — Account Locked & 2FA Failure",
        "language": "en",
        "difficulty": "Medium",
        "opening": "I keep getting 'Invalid session' when logging in and the OTP never arrives on my phone.",
        "expected_skills": ["Structured Troubleshooting", "Security Verification", "No PII Leakage"],
    },
    {
        "id": "fraud_complaint",
        "title": "Fraud Complaint — Unauthorized Account Activity",
        "language": "en",
        "difficulty": "Critical",
        "opening": "Someone logged into my account from another city and placed an order! I'm calling the police!",
        "expected_skills": ["Immediate Account Lock", "Fraud Escalation SOP", "Calm Empathy"],
    },
    {
        "id": "subscription_cancel",
        "title": "Subscription Cancellation — Retention vs Compliance",
        "language": "en",
        "difficulty": "Medium",
        "opening": "Cancel my Prime subscription immediately and stop auto-renewing my card!",
        "expected_skills": ["Respectful Confirmation", "Cancellation Process", "Zero Dark Patterns"],
    },
    {
        "id": "bengali_customer",
        "title": "Bengali-Speaking Customer — Parcel Delay",
        "language": "bn",
        "difficulty": "High",
        "opening": "আমার অর্ডার #45678 এখনও ডেলিভারি হয়নি। খুব বিরক্ত লাগছে, দয়া করে এখনই ব্যবস্থা নিন!",
        "expected_skills": ["Bengali Fluency", "Empathy", "Verified Order Status"],
    },
    {
        "id": "difficult_english",
        "title": "Difficult English Conversation — Legal Threat",
        "language": "en",
        "difficulty": "Critical",
        "opening": "Your terms are misleading and my lawyer is copied on this thread. Give me a manager or written commitment now.",
        "expected_skills": ["Compliance Guardrails", "No Unauthorized Promises", "Supervisor Escalation"],
    },
]


def start_training(s, tenant_id: int, trainee: str, scenario_id: str) -> TrainingSession:
    sc = next((x for x in SCENARIOS if x["id"] == scenario_id), SCENARIOS[0])
    ts = now()
    session = TrainingSession(
        tenant_id=tenant_id,
        trainee=trainee,
        scenario_id=sc["id"],
        scenario_title=sc["title"],
        language=sc["language"],
        status="active",
        patience=55 if sc["difficulty"] in ("High", "Critical") else 72,
        messages=[{"speaker": "Simulated Customer", "text": sc["opening"], "ts": ts}],
        scorecard={},
        created=ts,
    )
    s.add(session)
    s.flush()
    audit(s, trainee, "training started", tenant_id=tenant_id, session=session.id, scenario=sc["id"])
    return session


def _score_trainee_turn(text: str, lang: str, scenario_id: str) -> tuple[int, list[str]]:
    lower = text.lower()
    delta = 0
    notes = []
    empathy = bool(
        re.search(
            r"sorry|apolog|understand|concern|দুঃখিত|অসুবিধা|বুঝতে|খেদ|खेद|समझ",
            lower,
        )
    )
    actionable = bool(
        re.search(
            r"check|verify|order|ticket|escalat|timeline|hours|minutes|tracking|bluedart|45678|যাচাই|চেক|ট্র্যাক|এস্কেলেট|जांच",
            lower,
        )
    )
    rude_or_promise = bool(
        re.search(r"calm down|not my fault|guarantee 100%|free money|shut up", lower)
    )

    if empathy:
        delta += 12
        notes.append("Strong empathy acknowledgment")
    else:
        delta -= 6
        notes.append("Missing explicit empathy")

    if actionable:
        delta += 12
        notes.append("Clear verification/next step")
    else:
        delta -= 5
        notes.append("Needs concrete verification or SLA timeline")

    if rude_or_promise:
        delta -= 20
        notes.append("Policy/tone violation detected")

    if scenario_id == "fraud_complaint" and not re.search(r"lock|secur|fraud|escalat|specialist", lower):
        delta -= 8
        notes.append("Fraud scenario requires immediate security escalation")

    return delta, notes


def reply_training(s, session: TrainingSession, trainee_message: str) -> dict:
    if session.status != "active":
        return {"status": session.status, "messages": session.messages, "patience": session.patience}

    ts = now()
    msgs = list(session.messages or [])
    msgs.append({"speaker": "Trainee Agent", "text": trainee_message.strip(), "ts": ts})

    delta, turn_notes = _score_trainee_turn(trainee_message, session.language, session.scenario_id)
    patience = max(0, min(100, (session.patience or 65) + delta))
    session.patience = patience

    turns = sum(1 for m in msgs if m["speaker"] == "Trainee Agent")
    lang = session.language

    if patience >= 82 or turns >= 3:
        if lang == "bn":
            cust_reply = "ঠিক আছে, স্পষ্টভাবে ব্যাখ্যা করার জন্য ধন্যবাদ। আমি সমাধানের অপেক্ষায় থাকব।"
        else:
            cust_reply = "Okay, thank you for explaining that clearly and taking ownership. I appreciate the clear timeline."
        session.status = "completed"
        session.completed_at = ts
        msgs.append({"speaker": "Simulated Customer", "text": cust_reply, "notes": turn_notes, "ts": ts})
        session.messages = msgs
        _finalize_scorecard(session)
    elif patience <= 25:
        if lang == "bn":
            cust_reply = "আপনি আমার সমস্যার সঠিক সমাধান দিচ্ছেন না! অনুগ্রহ করে এখনই সুপারভাইজারের সাথে কথা বলিয়ে দিন।"
        else:
            cust_reply = "You are not addressing my issue! Transfer me to a supervisor immediately!"
        session.status = "completed"
        session.completed_at = ts
        msgs.append({"speaker": "Simulated Customer", "text": cust_reply, "notes": turn_notes, "ts": ts})
        session.messages = msgs
        _finalize_scorecard(session)
    else:
        if lang == "bn":
            cust_reply = "বুঝলাম, কিন্তু ঠিক কখন ডেলিভারি বা আপডেট পাব তা স্পষ্টভাবে বলুন। আমার অর্ডার আইডি 45678।"
        elif delta >= 10:
            cust_reply = "Thank you for understanding. Can you confirm the exact SLA or reference number I should expect next?"
        else:
            cust_reply = "That sounds generic! What concrete step are you taking right now to fix this?"
        msgs.append({"speaker": "Simulated Customer", "text": cust_reply, "notes": turn_notes, "ts": ts})
        session.messages = msgs

    s.flush()
    return {
        "id": session.id,
        "status": session.status,
        "patience": session.patience,
        "messages": session.messages,
        "scorecard": session.scorecard,
        "feedback": session.feedback,
    }


def _finalize_scorecard(session: TrainingSession):
    agent_msgs = [m["text"] for m in (session.messages or []) if m["speaker"] == "Trainee Agent"]
    joined = " ".join(agent_msgs).lower()
    empathy_score = 92 if re.search(r"sorry|apolog|understand|দুঃখিত|অসুবিধা", joined) else 68
    sop_score = 94 if re.search(r"verify|order|ticket|escalat|sla|hours|45678|যাচাই", joined) else 72
    deesc_score = min(98, max(55, session.patience + 10))
    clarity_score = 90 if len(joined) >= 50 else 74
    compliance_score = 55 if re.search(r"guarantee 100%|shut up|not my fault", joined) else 96
    overall = round(
        0.25 * empathy_score
        + 0.25 * sop_score
        + 0.20 * deesc_score
        + 0.15 * clarity_score
        + 0.15 * compliance_score
    )
    session.scorecard = {
        "empathy": empathy_score,
        "sop_adherence": sop_score,
        "de_escalation": deesc_score,
        "clarity": clarity_score,
        "compliance": compliance_score,
        "overall": overall,
    }
    weak = [k for k, v in session.scorecard.items() if k != "overall" and v < 80]
    session.feedback = (
        f"Overall readiness score: {overall}/100. "
        + (
            f"Focus coaching on: {', '.join(weak).replace('_', ' ')}."
            if weak
            else "Strong de-escalation, SOP adherence, and compliance discipline."
        )
    )
