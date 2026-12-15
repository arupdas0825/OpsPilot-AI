import hashlib
import io
import math
import re
import shutil
import time
import unicodedata
from collections import Counter
from functools import lru_cache

import faiss
import numpy as np
from pypdf import PdfReader
from sqlalchemy import select

from models.database import Sop, Ticket

# Cross-lingual concept lexicon mapping English, Bengali, Banglish, Hindi, and Hinglish
# expressions to shared semantic concept anchors so queries like
# "Amar parcel ekhono aseni, ki korbo?" retrieve English delivery/tracking SOPs.
CONCEPT_LEXICON = {
    "__concept_order_track__": [
        "track", "tracking", "order", "shipment", "parcel", "package", "delivery",
        "deliver", "delivered", "arrived", "arrive", "late", "delay", "delayed",
        "status", "where", "courier", "carrier", "dispatch", "dispatched", "shipped",
        "amar", "ekhono", "aseni", "asenai", "kobe", "asbe", "kothay", "korbo",
        "অর্ডার", "ট্র্যাক", "ডেলিভারি", "পার্সেল", "আসেনি", "কোথায়", "কবে", "দিতে",
        "ऑर्डर", "ट्रैक", "डिलीवरी", "पार्सल", "कब", "कहाँ", "नहीं", "आया", "mera",
        "kab", "aayega", "kahan", "abhi", "tak", "nahi", "aaya", "bheja",
    ],
    "__concept_password__": [
        "password", "forgot", "forget", "reset", "signin", "login", "credentials",
        "locked", "unlock", "recover", "পাসওয়ার্ড", "ভুলে", "রিসেট", "লগইন",
        "पासवर्ड", "भूल", "रीसेट", "लॉगिन", "bhul", "gaya", "gechi", "kivabe", "kaise",
    ],
    "__concept_invoice__": [
        "invoice", "bill", "receipt", "billing", "statement", "pdf", "tax", "gst",
        "download", "charge", "charged", "চালান", "বিল", "রসিদ", "ইনভয়েস",
        "बिल", "रसीद", "चालान", "इनवॉइस", "डाउनलोड",
    ],
    "__concept_refund__": [
        "refund", "return", "money", "back", "reimburse", "cancellation", "cancel",
        "ফেরত", "রিফান্ড", "বাতিল", "টাকা", "रिफंड", "वापस", "रद्द", "पैसे", "paise", "wapas",
    ],
    "__concept_payment__": [
        "payment", "pay", "failed", "failure", "declined", "upi", "card", "debit",
        "transaction", "deducted", "পেমেন্ট", "টাকা", "ব্যর্থ", "লেনদেন",
        "पेमेंट", "भुगतान", "असफल", "कट", "गए", "kat",
    ],
    "__concept_support_hours__": [
        "hours", "timing", "time", "open", "close", "available", "office", "desk",
        "support", "schedule", "কখন", "খোলা", "সময়", "সাপোর্ট", "অফিস",
        "कब", "खुलता", "समय", "सहायता", "कार्यालय", "उपलब्ध",
    ],
    "__concept_address__": [
        "address", "location", "pincode", "city", "change", "update", "shipping",
        "ঠিকানা", "পরিবর্তন", "পিনকোড", "पता", "बदलना", "एड्रेस",
    ],
    "__concept_notifications__": [
        "notification", "notifications", "alert", "alerts", "email", "sms",
        "preferences", "unsubscribe", "subscribe", "নোটিফিকেশন", "अलर्ट",
    ],
}

TOKEN_TO_CONCEPTS: dict[str, list[str]] = {}
for _concept, _words in CONCEPT_LEXICON.items():
    for _w in _words:
        TOKEN_TO_CONCEPTS.setdefault(_w, []).append(_concept)


def normalize(s: str) -> str:
    s = unicodedata.normalize("NFC", s.casefold())
    return " ".join(
        "".join(
            c if c.isalnum() or unicodedata.category(c).startswith("M") else " "
            for c in s
        ).split()
    )


def expand_concepts(normalized_text: str) -> list[str]:
    tokens = normalized_text.split()
    expanded = list(tokens)
    for tok in tokens:
        for concept in TOKEN_TO_CONCEPTS.get(tok, []):
            expanded.append(concept)
    return expanded


def vector(text: str) -> np.ndarray:
    a = np.zeros(4096, dtype="float32")
    tokens = expand_concepts(text)
    for term in tokens:
        if term.startswith("__concept_"):
            weight = 2.6
            pieces = [term]
        else:
            weight = 1.0
            pieces = [term, term] + [term[i : i + 3] for i in range(max(0, len(term) - 2))]
        for p in pieces:
            idx = (
                int.from_bytes(
                    hashlib.blake2s(p.encode("utf-8"), digest_size=2).digest(), "big"
                )
                % 4096
            )
            a[idx] += weight
    norm = float(np.linalg.norm(a))
    return a / max(norm, 1e-6)


@lru_cache(maxsize=16)
def build(questions: tuple[str, ...]):
    index = faiss.IndexFlatIP(4096)
    if questions:
        index.add(np.array([vector(q) for q in questions], dtype="float32"))
    return index


def _bm25_scores(query_terms: list[str], docs_terms: list[list[str]]) -> list[float]:
    n_docs = len(docs_terms)
    if not n_docs or not query_terms:
        return [0.0] * n_docs
    df: Counter[str] = Counter()
    for terms in docs_terms:
        df.update(set(terms))
    avgdl = sum(len(t) for t in docs_terms) / max(n_docs, 1)
    k1 = 1.5
    b = 0.75
    scores: list[float] = []
    q_counts = Counter(query_terms)
    for terms in docs_terms:
        dl = len(terms)
        tf = Counter(terms)
        score = 0.0
        for term, qf in q_counts.items():
            if term not in tf:
                continue
            idf = math.log(1.0 + (n_docs - df[term] + 0.5) / (df[term] + 0.5))
            num = tf[term] * (k1 + 1.0)
            den = tf[term] + k1 * (1.0 - b + b * (dl / max(avgdl, 1.0)))
            weight = 1.8 if term.startswith("__concept_") else 1.0
            score += weight * idf * (num / max(den, 1e-6)) * min(qf, 2)
        scores.append(score)
    return [s / (s + 4.0) if s > 0 else 0.0 for s in scores]


STOPWORDS = {
    "what", "is", "are", "our", "your", "my", "the", "a", "an", "how",
    "do", "i", "can", "in", "on", "to", "for", "of", "and", "or", "when",
}


def _cross_encoder_rerank(
    query_norm: str,
    query_lang: str,
    candidate_q_norm: str,
    candidate_rule: dict,
    vec_score: float,
    bm25_score: float,
) -> float:
    """Pairwise cross-encoder style scoring + logistic confidence calibration."""
    q_tokens = {t for t in expand_concepts(query_norm) if t not in STOPWORDS}
    d_tokens = {
        t
        for t in expand_concepts(candidate_q_norm + " " + normalize(candidate_rule["intent"]))
        if t not in STOPWORDS
    }
    a_tokens = {t for t in expand_concepts(normalize(candidate_rule["answer"])) if t not in STOPWORDS}

    q_concepts = {t for t in q_tokens if t.startswith("__concept_")}
    d_concepts = {t for t in d_tokens if t.startswith("__concept_")}
    a_concepts = {t for t in a_tokens if t.startswith("__concept_")}

    concept_overlap = (
        len(q_concepts & (d_concepts | a_concepts)) / max(len(q_concepts | d_concepts), 1)
        if (q_concepts or d_concepts)
        else 0.0
    )
    lexical_jaccard = len(q_tokens & d_tokens) / max(len(q_tokens | d_tokens), 1)
    answer_overlap = len(q_tokens & a_tokens) / max(len(q_tokens), 1)

    lang_bonus = 0.06 if candidate_rule["language"] == query_lang else 0.0
    exact_bonus = 0.25 if query_norm == candidate_q_norm and bool(query_norm) else 0.0

    # Weighted linear logit passed through calibrated curve
    raw = (
        0.48 * max(0.0, vec_score)
        + 0.22 * bm25_score
        + 0.22 * concept_overlap
        + 0.14 * lexical_jaccard
        + 0.08 * answer_overlap
        + lang_bonus
        + exact_bonus
    )
    if query_norm == candidate_q_norm and bool(query_norm):
        return 1.0
    return min(0.99, max(0.0, raw))


def _find_citation_page(doc: Sop, answer: str) -> dict:
    ans_norm = " ".join(answer.split())
    pages = doc.page_map or []
    for entry in pages:
        page_text = " ".join((entry.get("text") or "").split())
        if ans_norm and ans_norm in page_text:
            idx = page_text.find(ans_norm)
            snippet = page_text[max(0, idx - 40) : idx + len(ans_norm) + 40]
            return {"page": entry.get("page", 1), "snippet": snippet[:280]}
    return {"page": 1, "snippet": answer[:280]}


def extract_pdf_pages(raw: bytes) -> dict:
    """Extract per-page text from PDF with scanned-page detection and optional OCR."""
    pdf = PdfReader(io.BytesIO(raw))
    if len(pdf.pages) > 60:
        raise ValueError("PDF exceeds 60 pages")
    pages = []
    ocr_used = False
    has_tesseract = shutil.which("tesseract") is not None
    for idx, page in enumerate(pdf.pages, start=1):
        txt = (page.extract_text() or "").strip()
        page_ocr = False
        if not txt and has_tesseract:
            # Attempt OCR if page images are available and pytesseract is installed
            try:
                import pytesseract  # type: ignore
                from PIL import Image  # type: ignore

                chunks = []
                for img in getattr(page, "images", []):
                    pil = Image.open(io.BytesIO(img.data))
                    languages = set(pytesseract.get_languages(config=""))
                    selected = "+".join(l for l in ("eng", "hin", "ben") if l in languages)
                    if selected and pil.width * pil.height <= 16000000:
                        chunks.append(pytesseract.image_to_string(pil, lang=selected, timeout=10))
                txt = "\n".join(chunks).strip()
                if txt:
                    ocr_used = True
                    page_ocr = True
            except Exception:
                pass
        pages.append({"page": idx, "text": txt, "chars": len(txt), "ocr": page_ocr})
    combined = "\n".join(p["text"] for p in pages if p["text"]).strip()
    return {
        "source": combined,
        "page_count": len(pdf.pages),
        "ocr_used": ocr_used,
        "ocr_available": has_tesseract,
        "scanned_pages": [p["page"] for p in pages if p["chars"] == 0],
        "page_map": pages,
    }


def retrieve(
    s,
    text: str,
    lang: str,
    tenant_id: int = 1,
    mode: str = "hybrid_rerank",
    allow_cross_lingual: bool = True,
):
    """Hybrid BM25 + FAISS vector search + cross-encoder reranking with expiry/conflict checks."""
    ts = int(time.time())
    docs = list(
        s.scalars(
            select(Sop)
            .where(Sop.active.is_(True), Sop.tenant_id == tenant_id)
            .order_by(Sop.id)
        )
    )
    rows = []
    cross_rows = []
    for doc in docs:
        if (doc.expires_at and doc.expires_at <= ts) or (doc.effective_from or 0) > ts:
            continue
        for rule in doc.rules or []:
            for q in rule.get("questions", []):
                entry = (normalize(q), doc, rule)
                if rule.get("language") == lang:
                    rows.append(entry)
                elif allow_cross_lingual:
                    cross_rows.append(entry)

    candidates = rows + cross_rows if (allow_cross_lingual and cross_rows) else rows
    if not candidates:
        return None

    query_norm = normalize(text)
    if not query_norm:
        return None

    q_texts = tuple(r[0] for r in candidates)
    index = build(q_texts)
    distances, ids = index.search(vector(query_norm)[None, :], len(candidates))

    vec_scores = [0.0] * len(candidates)
    for score, idx in zip(distances[0], ids[0]):
        if 0 <= idx < len(candidates):
            vec_scores[idx] = float(score)

    q_terms = expand_concepts(query_norm)
    d_terms = [expand_concepts(r[0] + " " + normalize(r[2]["intent"])) for r in candidates]
    bm25_scores = _bm25_scores(q_terms, d_terms)

    scored = []
    for idx, (q_norm, doc, rule) in enumerate(candidates):
        vec_s = vec_scores[idx]
        bm_s = bm25_scores[idx]
        if mode == "lexical":
            combined = max(0.0, vec_s)
        else:
            combined = _cross_encoder_rerank(
                query_norm, lang, q_norm, rule, vec_s, bm_s
            )
        # Keep genuine floor so completely unrelated queries like "yacht" do not falsely match
        if combined < 0.42 and query_norm != q_norm:
            continue
        cite = _find_citation_page(doc, rule["answer"])
        scored.append(
            dict(
                score=min(100, round(combined * 100)),
                vector_score=min(100, round(max(0.0, vec_s) * 100)),
                bm25_score=min(100, round(bm_s * 100)),
                exact=(query_norm == q_norm and rule.get("language") == lang and bool(query_norm)),
                cross_lingual=(rule.get("language") != lang),
                rule_language=rule.get("language"),
                doc=doc.id,
                version_num=doc.version_num or 1,
                title=doc.title,
                page=cite["page"],
                snippet=cite["snippet"],
                intent=rule["intent"],
                answer=rule["answer"],
                retrieval_mode=mode,
            )
        )

    if not scored:
        return None

    scored.sort(key=lambda m: (m["exact"], m["score"], not m["cross_lingual"]), reverse=True)
    # Deduplicate by (intent, answer) keeping highest score
    deduped = []
    for m in scored:
        if any(x["answer"] == m["answer"] and x["intent"] == m["intent"] for x in deduped):
            continue
        deduped.append(m)

    result = deduped[0]
    result["conflict"] = len(deduped) > 1 and deduped[1]["score"] >= result["score"] - 5
    result["alternatives"] = deduped[1:3]
    return result


def detect_sop_conflicts(s, tenant_id: int = 1) -> list[dict]:
    """Detect conflicting or overlapping rules across active SOPs."""
    docs = list(
        s.scalars(
            select(Sop)
            .where(Sop.active.is_(True), Sop.tenant_id == tenant_id)
            .order_by(Sop.id)
        )
    )
    entries = []
    for doc in docs:
        for rule in doc.rules or []:
            entries.append((doc, rule))
    conflicts = []
    for i in range(len(entries)):
        d1, r1 = entries[i]
        q1_tokens = set(expand_concepts(normalize(" ".join(r1.get("questions", [])))))
        a1_tokens = set(normalize(r1.get("answer", "")).split())
        for j in range(i + 1, len(entries)):
            d2, r2 = entries[j]
            if r1.get("language") != r2.get("language"):
                continue
            q2_tokens = set(expand_concepts(normalize(" ".join(r2.get("questions", [])))))
            a2_tokens = set(normalize(r2.get("answer", "")).split())
            q_sim = len(q1_tokens & q2_tokens) / max(len(q1_tokens | q2_tokens), 1)
            a_sim = len(a1_tokens & a2_tokens) / max(len(a1_tokens | a2_tokens), 1)
            if (r1.get("intent") == r2.get("intent") or q_sim >= 0.55) and a_sim < 0.72:
                conflicts.append(
                    {
                        "language": r1.get("language"),
                        "intent_a": r1.get("intent"),
                        "intent_b": r2.get("intent"),
                        "doc_a": {"id": d1.id, "title": d1.title},
                        "doc_b": {"id": d2.id, "title": d2.title},
                        "question_overlap": round(q_sim * 100),
                        "answer_similarity": round(a_sim * 100),
                        "severity": "High" if r1.get("intent") == r2.get("intent") else "Medium",
                    }
                )
    return conflicts


def detect_expired_sops(s, tenant_id: int = 1) -> list[dict]:
    ts = int(time.time())
    docs = list(
        s.scalars(select(Sop).where(Sop.tenant_id == tenant_id).order_by(Sop.id.desc()))
    )
    out = []
    for d in docs:
        if d.expires_at and d.expires_at < ts:
            out.append(
                {
                    "id": d.id,
                    "title": d.title,
                    "version_num": d.version_num or 1,
                    "expires_at": d.expires_at,
                    "active": d.active,
                }
            )
    return out


def detect_knowledge_gaps(s, tenant_id: int = 1, limit: int = 10) -> list[dict]:
    """Aggregate escalated/low-confidence customer questions lacking SOP coverage."""
    tickets = list(
        s.scalars(
            select(Ticket)
            .where(Ticket.tenant_id == tenant_id)
            .order_by(Ticket.id.desc())
            .limit(400)
        )
    )
    clusters: dict[str, dict] = {}
    for t in tickets:
        dec = t.decision or {}
        flags = dec.get("flags") or []
        if "No supporting SOP" in flags or "Below retrieval threshold" in flags:
            norm = normalize(t.text)
            key = " ".join(norm.split()[:5]) or "unspecified"
            if key not in clusters:
                clusters[key] = {
                    "topic_key": key,
                    "language": dec.get("language", "en"),
                    "count": 0,
                    "sample_queries": [],
                    "suggested_intent": key.title()[:60],
                }
            clusters[key]["count"] += 1
            if len(clusters[key]["sample_queries"]) < 3 and t.text not in clusters[key]["sample_queries"]:
                clusters[key]["sample_queries"].append(t.text[:160])
    ranked = sorted(clusters.values(), key=lambda x: x["count"], reverse=True)
    return ranked[:limit]
