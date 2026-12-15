import base64
import hashlib
import hmac
import re
import secrets
import time
import unicodedata
from urllib.parse import urlencode

import pyotp
from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException
from jose import JWTError, jwt

from core.config import AUDIT, ENTRA_CLIENT_ID, ENTRA_REDIRECT_URI, ENTRA_TENANT_ID, HOOK

PII_PATTERNS = [
    ("IN_PAN", r"(?<![a-z0-9])[a-z]{5}\s*\d{4}\s*[a-z](?![a-z0-9])", "PAN", 0.99),
    ("IN_GSTIN", r"\b\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]\b", "GSTIN", 0.98),
    ("IN_IFSC", r"\b[A-Z]{4}0[A-Z0-9]{6}\b", "IFSC", 0.96),
    (
        "UPI_ID",
        r"(?<![\w.+-])[\w.+-]+@(?:okicici|okhdfcbank|okaxis|oksbi|ybl|paytm|upi|ibl|axl)\b",
        "UPI",
        0.97,
    ),
    ("EMAIL_ADDRESS", r"(?<![\w.+-])[\w.+-]+@[\w.-]+\.\w+", "EMAIL", 0.99),
    (
        "IN_AADHAAR",
        r"\b\d{4}[\s-]\d{4}[\s-]\d{4}\b",
        "AADHAAR",
        0.98,
    ),
    (
        "SECRET",
        r"\b(?:a/c|account|acct|bank|otp|pin|cvv|password)(?:\s*(?:number|no\.?|is))?\s*[:#=-]?\s*[0-9][0-9 .-]*",
        "SECRET",
        0.99,
    ),
    ("PHONE_OR_CARD", r"\+?\(?(?:\d[ \t()./-]*){5,}\d", "NUMBER", 0.95),
]


def _normalize_digits(text: str) -> str:
    s = unicodedata.normalize("NFKC", text)
    return "".join(
        str(unicodedata.decimal(x)) if x.isdecimal() else x
        for x in s
        if unicodedata.category(x) != "Cf"
    )


def analyze_pii(text: str) -> dict:
    """Presidio-compatible PII detector with custom Indian identity rules."""
    original = "".join(c for c in unicodedata.normalize("NFKC", text) if unicodedata.category(c) != "Cf")
    s = _normalize_digits(original)
    entities = []
    occupied: list[tuple[int, int]] = []
    for entity_type, pattern, tag, score in PII_PATTERNS:
        flags = re.I
        for m in re.finditer(pattern, s, flags=flags):
            if any(not (m.end() <= a or m.start() >= b) for a, b in occupied):
                continue
            occupied.append((m.start(), m.end()))
            entities.append(
                {
                    "entity_type": entity_type,
                    "tag": tag,
                    "start": m.start(),
                    "end": m.end(),
                    "score": score,
                    "recognizer": "OpsPilotIndianPresidioRecognizer",
                }
            )
    redacted = original
    for entity in sorted(entities, key=lambda e: e["start"], reverse=True):
        redacted = redacted[:entity["start"]] + "[" + entity["tag"] + "]" + redacted[entity["end"]:]
    return {
        "redacted": redacted,
        "entities": entities,
        "count": len(entities),
        "engine": "presidio-compatible-in-v2",
    }


def redact(text: str) -> str:
    return analyze_pii(text)["redacted"]


def digest(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


def password(s: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    return (
        salt
        + ":"
        + hashlib.scrypt(s.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1).hex()
    )


def _fernet() -> Fernet:
    key = hashlib.sha256(("opspilot-vault:" + AUDIT).encode()).digest()
    return Fernet(base64.urlsafe_b64encode(key))


def encrypt_secret(plaintext: str) -> str:
    if not plaintext:
        return ""
    return _fernet().encrypt(plaintext.encode("utf-8")).decode("ascii")


def decrypt_secret(ciphertext: str) -> str:
    if not ciphertext:
        return ""
    try:
        return _fernet().decrypt(ciphertext.encode("ascii")).decode("utf-8")
    except InvalidToken:
        return ""


def generate_mfa_secret() -> str:
    return pyotp.random_base32()


def mfa_uri(username: str, secret: str, issuer: str = "OpsPilot AI") -> str:
    return pyotp.TOTP(secret).provisioning_uri(name=username, issuer_name=issuer)


def verify_totp(secret: str, code: str) -> bool:
    if not secret or not code or not code.strip().isdigit():
        return False
    return pyotp.TOTP(secret).verify(code.strip(), valid_window=1)


def build_oidc_auth_url(state: str, nonce: str) -> dict:
    configured = bool(ENTRA_CLIENT_ID)
    params = {
        "client_id": ENTRA_CLIENT_ID or "demo-entra-client-id",
        "response_type": "code",
        "redirect_uri": ENTRA_REDIRECT_URI,
        "response_mode": "query",
        "scope": "openid profile email User.Read",
        "state": state,
        "nonce": nonce,
    }
    authority = f"https://login.microsoftonline.com/{ENTRA_TENANT_ID}/oauth2/v2.0/authorize"
    return {
        "configured": configured,
        "authority": authority,
        "authorization_url": f"{authority}?{urlencode(params)}",
        "redirect_uri": ENTRA_REDIRECT_URI,
        "protocol": "OAuth 2.0 / OIDC (Microsoft Entra ID)",
    }


def sign_oidc_assertion(sub: str, username: str, role: str, tenant_id: int) -> str:
    now_ts = int(time.time())
    payload = {
        "iss": f"https://login.microsoftonline.com/{ENTRA_TENANT_ID}/v2.0",
        "sub": sub,
        "preferred_username": username,
        "roles": [role],
        "tid": tenant_id,
        "iat": now_ts,
        "exp": now_ts + 300,
    }
    return jwt.encode(payload, AUDIT, algorithm="HS256")


def verify_oidc_assertion(token: str) -> dict:
    try:
        return jwt.decode(token, AUDIT, algorithms=["HS256"])
    except JWTError as exc:
        raise HTTPException(401, "Invalid OIDC token") from exc


def signature(ts: str, body: bytes) -> str:
    return hmac.new(HOOK.encode(), ts.encode() + b"." + body, "sha256").hexdigest()


def verify_hook(ts: str, sig: str, body: bytes):
    if (
        not re.fullmatch("[0-9]{10}", ts)
        or abs(time.time() - int(ts)) > 300
        or not hmac.compare_digest(
            signature(ts, body), sig.encode().hex() if not sig.isascii() else sig
        )
    ):
        raise HTTPException(401, "Invalid webhook signature or timestamp")
