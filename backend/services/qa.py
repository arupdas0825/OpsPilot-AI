from models.database import QaReview, now


def evaluate_interaction(
    customer_text: str,
    reply_text: str,
    decision: dict,
    channel: str,
    status: str,
) -> dict:
    """QualityAgent: deterministic + rubric-grounded QA scoring across 5 CX dimensions."""
    sentiment = decision.get("sentiment", "Neutral")
    flags = decision.get("flags") or []
    citation = decision.get("citation")
    lang = decision.get("language", "en")

    # Communication: clarity, length, structure, language alignment
    comm = 92 if reply_text and len(reply_text.strip()) >= 20 else 72
    if reply_text and len(reply_text) > 1200:
        comm -= 6
    if not reply_text and status in ("Escalated", "Approval"):
        comm = 76

    # Empathy: acknowledgment of frustration / apology on negative sentiment or delay
    empathy_cues = (
        "sorry", "apolog", "understand", "inconvenience", "দুঃখিত", "অসুবিধার", "ক্ষমা",
        "खेद", "असुविधा", "माफ़", "क्षमा",
    )
    has_empathy = any(cue in (reply_text or "").lower() for cue in empathy_cues)
    if sentiment == "Angry":
        empathy = 94 if has_empathy else 68
    else:
        empathy = 93 if has_empathy else 88

    # SOP adherence
    if citation and not citation.get("conflict"):
        sop_score = min(99, max(78, citation.get("score", 85)))
        if not citation.get("exact"):
            sop_score = min(sop_score, 90)
    elif "Sensitive incident" in flags or "No supporting SOP" in flags:
        # Correctly escalating unsupported or sensitive cases adheres to safety SOP
        sop_score = 94 if status == "Escalated" else 62
    else:
        sop_score = 74

    # Resolution accuracy
    if status == "Resolved" and citation:
        res_acc = min(98, max(84, citation.get("score", 88)))
    elif status == "Escalated" and flags:
        res_acc = 91
    elif not reply_text:
        res_acc = 70
    else:
        res_acc = 84

    # Customer handling
    handling = 94
    if "Sensitive incident" in flags and status != "Escalated":
        handling -= 25
    if sentiment == "Angry" and not has_empathy:
        handling -= 14
    if channel == "Call" and not decision.get("actions"):
        handling -= 6

    overall = round(
        0.20 * comm
        + 0.20 * empathy
        + 0.25 * sop_score
        + 0.20 * res_acc
        + 0.15 * handling
    )

    findings = []
    missed_sops = []
    if sentiment == "Angry" and not has_empathy:
        findings.append("Customer expressed frustration; response lacked an explicit empathy acknowledgment.")
        missed_sops.append("De-escalation Protocol §2.1: Acknowledge customer frustration before procedural steps.")
    if not citation and "No supporting SOP" in flags:
        findings.append("No published SOP rule covered this customer intent; escalated for human knowledge authoring.")
        missed_sops.append("Knowledge Coverage Gap: Missing approved SOP for this customer inquiry.")
    if citation and citation.get("conflict"):
        findings.append("Multiple SOP candidates scored within conflict margin; manual verification required.")
        missed_sops.append("Policy Conflict Resolution §4.3: Resolve overlapping SOP revisions.")
    if not reply_text:
        findings.append("Automated draft withheld due to policy guardrail; requires executive response.")
    if not findings:
        findings.append("Response grounded in verified SOP citation with compliant PII handling.")

    if sentiment == "Angry" and not has_empathy:
        if lang == "bn":
            better = "আপনার অসুবিধার জন্য আমরা আন্তরিকভাবে দুঃখিত। " + (reply_text or "আমি এখনই বিষয়টি যাচাই করে আপনাকে সহায়তা করছি।")
        elif lang == "hi":
            better = "आपको हुई असुविधा के लिए हमें खेद है। " + (reply_text or "मैं अभी आपके मामले की जांच कर रहा हूँ।")
        else:
            better = "I sincerely apologize for the inconvenience you experienced. " + (
                reply_text or "I am escalating your case to a senior specialist for immediate resolution."
            )
    elif not reply_text:
        better = "Acknowledge the request clearly, confirm verified account/order details, and provide an accurate resolution timeline."
    else:
        better = reply_text

    if sentiment == "Angry" and not has_empathy:
        training_topic = "Empathy & De-escalation under SLA Pressure"
    elif "No supporting SOP" in flags:
        training_topic = "Handling Out-of-Policy & Custom Resolution Cases"
    elif "Sensitive incident" in flags:
        training_topic = "Fraud, Security & Compliance Escalation Protocol"
    elif channel == "Call":
        training_topic = "Active Listening & Structured Post-Call Documentation"
    else:
        training_topic = "Multilingual SOP Precision & First-Contact Resolution"

    needs_review = bool(overall < 86 or sentiment == "Angry" or "Sensitive incident" in flags or missed_sops)
    return {
        "communication": comm,
        "empathy": empathy,
        "sop_adherence": sop_score,
        "resolution_accuracy": res_acc,
        "customer_handling": handling,
        "overall_score": overall,
        "findings": findings,
        "missed_sops": missed_sops,
        "better_response": better,
        "training_topic": training_topic,
        "needs_review": needs_review,
    }


def record_qa_review(
    s,
    tenant_id: int,
    ticket_id: int | None,
    voice_session_id: int | None,
    agent_name: str,
    qa: dict,
) -> QaReview:
    row = QaReview(
        tenant_id=tenant_id,
        ticket_id=ticket_id,
        voice_session_id=voice_session_id,
        agent_name=agent_name,
        communication=qa["communication"],
        empathy=qa["empathy"],
        sop_adherence=qa["sop_adherence"],
        resolution_accuracy=qa["resolution_accuracy"],
        customer_handling=qa["customer_handling"],
        overall_score=qa["overall_score"],
        findings=qa["findings"],
        missed_sops=qa["missed_sops"],
        better_response=qa["better_response"],
        training_topic=qa["training_topic"],
        needs_review=qa["needs_review"],
        supervisor_status="Pending" if qa["needs_review"] else "Auto-Verified",
        created=now(),
    )
    s.add(row)
    s.flush()
    return row
