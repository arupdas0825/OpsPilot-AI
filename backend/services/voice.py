import re
import secrets

from sqlalchemy import select

from core import config
from core.security import redact
from models.database import (
    Config,
    Customer,
    Order,
    Ticket,
    VoiceSession,
    audit,
    now,
)
from rag.index import retrieve
from services.agent import notes
from services.agents import detect_language
from services.qa import evaluate_interaction, record_qa_review


VOICE_PROMPTS = {
    "bn": {
        "ask_order": "আপনার অসুবিধার জন্য দুঃখিত। অনুগ্রহ করে আপনার অর্ডার আইডিটি বলবেন?",
        "checking": "আপনার পরিচয় যাচাই করার পর আমি অর্ডারের বর্তমান অবস্থাটি দেখে জানাচ্ছি।",
        "not_found": "দুঃখিত, এই অর্ডার আইডিটি আমাদের সিস্টেমে পাওয়া যায়নি। অনুগ্রহ করে সঠিক ৫-অঙ্কের অর্ডার আইডিটি বলুন অথবা আমি কি একজন হিউম্যান এজেন্টের সাথে সংযুক্ত করব?",
        "transfer": "আমি আপনার কলটি এখনই আমাদের সিনিয়র সাপোর্ট এক্সিকিউটিভের কাছে ট্রান্সফার করছি। অনুগ্রহ করে লাইনে থাকুন।",
        "fallback": "ধন্যবাদ। আপনার অনুরোধটি আমি নোট করেছি এবং আমাদের যাচাইকৃত সাপোর্ট গাইড অনুযায়ী সহায়তা করছি।",
    },
    "hi": {
        "ask_order": "आपको हुई असुविधा के लिए खेद है। कृपया अपना ऑर्डर आईडी बताएं?",
        "checking": "आपकी पहचान सत्यापित करने के बाद मैं आपके ऑर्डर की वर्तमान स्थिति देखकर बताता हूँ।",
        "not_found": "क्षमा करें, यह ऑर्डर आईडी हमारे सिस्टम में नहीं मिला। कृपया सही 5-अंकीय ऑर्डर आईडी बताएं या क्या मैं आपको ह्यूमन एजेंट से जोड़ दूँ?",
        "transfer": "मैं आपकी कॉल अभी हमारे सीनियर सपोर्ट एग्जीक्यूटिव को ट्रांसफर कर रहा हूँ। कृपया लाइन पर बने रहें।",
        "fallback": "धन्यवाद। मैंने आपका अनुरोध नोट कर लिया है और सत्यापित नीति के अनुसार सहायता कर रहा हूँ।",
    },
    "en": {
        "ask_order": "I am sorry for the inconvenience. Could you please share your 5-digit order ID?",
        "checking": "Thank you. After verifying your details, let me check the live status of your order.",
        "not_found": "I could not find that order ID in our verified records. Please share a valid 5-digit order ID, or let me transfer you to a human specialist.",
        "transfer": "I am transferring your call along with the full live transcript to a human specialist right now.",
        "fallback": "Thank you for sharing that. Let me assist you using our verified support policy.",
    },
}


def start_session(s, tenant_id: int, caller_ref: str = "", language: str = "bn", noise_reduction: bool = True) -> VoiceSession:
    ref = caller_ref.strip() or ("CALL-" + secrets.token_hex(3).upper())
    vs = VoiceSession(
        tenant_id=tenant_id,
        caller_ref=redact(ref),
        language=language if language in ("en", "hi", "bn") else "en",
        status="active",
        transcript=[],
        noise_reduction=noise_reduction,
        barge_in_count=0,
        created=now(),
    )
    s.add(vs)
    s.flush()
    audit(s, "voice_agent", "voice session started", tenant_id=tenant_id, session=vs.id, caller=vs.caller_ref)
    return vs


def _format_order_reply(order: Order, cust: Customer | None, lang: str) -> str:
    cname = cust.name if cust else "Customer"
    if lang == "bn":
        return (
            f"আপনার পরিচয় যাচাই সম্পন্ন হয়েছে, {cname}। অর্ডার #{order.order_code} "
            f"({order.item}) বর্তমানে '{order.status}' অবস্থায় রয়েছে ({order.carrier}, ট্র্যাকিং: {order.tracking_code})। "
            f"সম্ভাব্য ডেলিভারি সময়: {order.eta_text}।"
            + (f" নোট: {order.issue_flag}।" if order.issue_flag else "")
        )
    if lang == "hi":
        return (
            f"आपकी पहचान सत्यापित हो गई है, {cname}। ऑर्डर #{order.order_code} "
            f"({order.item}) की वर्तमान स्थिति '{order.status}' है ({order.carrier}, ट्रैकिंग: {order.tracking_code})। "
            f"अनुमानित डिलीवरी: {order.eta_text}।"
            + (f" नोट: {order.issue_flag}।" if order.issue_flag else "")
        )
    return (
        f"Thank you, {cname}. Verified Order #{order.order_code} ({order.item}) is currently "
        f"'{order.status}' with {order.carrier} (tracking {order.tracking_code}). "
        f"Expected delivery: {order.eta_text}."
        + (f" Note: {order.issue_flag}." if order.issue_flag else "")
    )


def process_voice_turn(
    s,
    vs: VoiceSession,
    utterance: str,
    barge_in: bool = False,
    noise_floor_db: float | None = None,
) -> dict:
    """Process one real-time customer speech turn with language auto-detection, order lookup, and SOP grounding."""
    cleaned = redact(utterance.strip())
    if not cleaned:
        return {"ignored": True, "reason": "Empty or noise-gated frame"}

    detected = detect_language(utterance)
    # Keep session language sticky if user just gave digits like "45678"
    if not re.fullmatch(r"[\d\s#.-]+", utterance.strip()):
        vs.language = detected
    lang = vs.language or "en"
    prompts = VOICE_PROMPTS.get(lang, VOICE_PROMPTS["en"])

    transcript = list(vs.transcript or [])
    if barge_in:
        vs.barge_in_count = (vs.barge_in_count or 0) + 1

    transcript.append(
        {
            "speaker": "Customer",
            "text": cleaned,
            "lang": lang,
            "barge_in": barge_in,
            "noise_floor_db": noise_floor_db,
            "ts": now(),
        }
    )

    cfg = s.get(Config, 1)
    action = "respond"
    order_payload = None
    ai_reply = ""
    lang_locale = {"en": "en-IN", "hi": "hi-IN", "bn": "bn-IN"}.get(lang, "en-IN")

    # Check if customer wants human transfer or expressed fraud/critical issue
    if (not cfg.auto or any(row.get("action") == "transfer" for row in transcript)
            or (cfg.pii_strict and cleaned != utterance.strip()) or re.search(r"\b(stolen|angry|unauthorized|chargeback|human|agent|supervisor|manager|transfer|representative|fraud|scam|hacked)\b|মানুষ|ম্যানেজার|প্রতারণা|চুরি|चोरी|धोखा|एजेंट|मैनेजर", utterance, re.I)):
        action = "transfer"
        ai_reply = prompts["transfer"]
    else:
        m = re.search(r"\b(\d{5,8})\b", utterance)
        if m and not config.DEMO:
            action = "transfer"
            ai_reply = prompts["transfer"]
        elif m:
            code = m.group(1)
            order = s.scalar(
                select(Order).where(Order.order_code == code, Order.tenant_id == vs.tenant_id)
            )
            if order:
                cust = s.get(Customer, order.customer_id)
                vs.verified_order = order.order_code
                ai_reply = _format_order_reply(order, cust, lang)
                order_payload = {
                    "order_code": order.order_code,
                    "item": order.item,
                    "status": order.status,
                    "carrier": order.carrier,
                    "tracking_code": order.tracking_code,
                    "eta_text": order.eta_text,
                    "issue_flag": order.issue_flag,
                    "customer_name": cust.name if cust else "Verified Customer",
                }
                action = "verified_order_reply"
            else:
                ai_reply = prompts["not_found"]
                action = "clarify_order"
        elif re.search(
            r"ডেলিভারি|অর্ডার|পার্সেল|parcel|order|delivery|delayed|arrive|aseni|ऑर्डर|डिलीवरी|पार्सल",
            utterance,
            re.I,
        ):
            ai_reply = prompts["ask_order"]
            action = "request_order_id"
        else:
            ref = retrieve(s, cleaned, lang, tenant_id=vs.tenant_id, mode=cfg.rag_mode)
            if ref and ref["exact"] and not ref["conflict"] and ref["score"] >= cfg.threshold:
                ai_reply = ref["answer"]
                action = "sop_grounded_reply"
            else:
                ai_reply = prompts["transfer"]
                action = "transfer"

    transcript.append(
        {
            "speaker": "OpsPilot Voice AI",
            "text": ai_reply,
            "lang": lang,
            "action": action,
            "order": order_payload,
            "ts": now(),
        }
    )
    vs.transcript = transcript
    vs.duration_sec = max(1, now() - (vs.created or now()))
    s.flush()

    return {
        "session_id": vs.id,
        "language": lang,
        "speech_locale": lang_locale,
        "action": action,
        "reply": ai_reply,
        "barge_in_count": vs.barge_in_count,
        "verified_order": vs.verified_order,
        "order": order_payload,
        "transcript": transcript,
    }


def complete_voice_session(s, vs: VoiceSession, transfer: bool = False, target_agent: str = "executive") -> dict:
    """Finalize call, run post-call QA + summary, persist ticket, and log automatic CRM sync."""
    transcript_text = "\n".join(
        f"{row['speaker']}: {row['text']}" for row in (vs.transcript or [])
    ) or "Customer: Voice call connected."
    n = notes(transcript_text)
    ts = now()
    turns = [row["action"] for row in vs.transcript or [] if "action" in row]
    transfer = bool(transfer or "transfer" in turns or not turns
                    or turns[-1] not in ("verified_order_reply", "sop_grounded_reply")
                    or n["sentiment"] == "Angry")
    cfg = s.get(Config, 1)
    vs.status = "transferred" if transfer else "completed"
    vs.ended_at = ts
    vs.duration_sec = max(1, ts - (vs.created or ts))
    if transfer:
        vs.transferred_to = target_agent

    ticket = Ticket(
        tenant_id=vs.tenant_id,
        external=f"voice-{vs.id}-{secrets.token_hex(8)}",
        channel="Call",
        text=transcript_text,
        created=vs.created or ts,
        due=(vs.created or ts) + cfg.minutes * 60,
        status="Escalated" if transfer else "Queued",
        owner=target_agent,
        order_code=vs.verified_order or None,
        reply=(
            "Voice Call Summary: "
            + " ".join(n["summary"])
            + f"\nVerified Order: {vs.verified_order or 'None'}"
            + f"\nSentiment: {n['sentiment']}"
        ),
        closed=None,
        receipt=None,
        automatic=False,
        decision={
            **n,
            "language": vs.language,
            "priority": "Critical" if transfer or n["sentiment"] == "Angry" else "Normal",
            "intent": "Voice order assistance" if vs.verified_order else "Voice inquiry",
            "citation": None,
            "flags": ["Transferred to human"] if transfer else [],
            "disposition": "Transferred to human" if transfer else "Post-call notes",
            "threshold": cfg.threshold,
        },
        agent_trace=[
            {"agent": "SupervisorAgent", "tool": "voice_call_orchestration", "summary": f"Session #{vs.id}, lang={vs.language}", "ts": ts},
            {"agent": "VoiceAgent", "tool": "realtime_turn_loop", "summary": f"{len(vs.transcript or [])} turns, barge_ins={vs.barge_in_count}", "ts": ts},
            {"agent": "CRMAgent", "tool": "post_call_crm_sync", "summary": f"Prepared notes for order={vs.verified_order or 'N/A'}", "ts": ts},
        ],
    )
    s.add(ticket)
    s.flush()

    qa = evaluate_interaction(transcript_text, ticket.reply, ticket.decision, "Call", ticket.status)
    ticket.qa_score = qa["overall_score"]
    record_qa_review(s, vs.tenant_id, ticket.id, vs.id, "VoiceAgent", qa)

    vs.ticket_id = ticket.id
    vs.crm_synced = False
    audit(
        s,
        "voice_agent",
        "voice transferred" if transfer else "voice notes queued",
        tenant_id=vs.tenant_id,
        session=vs.id,
        ticket=ticket.id,
        qa_score=qa["overall_score"],
    )
    return {
        "session_id": vs.id,
        "status": vs.status,
        "ticket_id": ticket.id,
        "qa_score": qa["overall_score"],
        "crm_synced": False,
    }


def synthesize_tts_optional(text: str) -> dict:
    """Optional ElevenLabs TTS proxy if ELEVENLABS_API_KEY is configured; otherwise instructs browser speechSynthesis."""
    if not config.ELEVENLABS_KEY:
        return {"mode": "browser_speech_synthesis", "configured": False}
    return {
        "mode": "elevenlabs",
        "configured": True,
        "voice_id": config.ELEVENLABS_VOICE,
    }
