"""Cryptographic password hashing, OTP/token hashing, and signed OAuth state helpers."""

from __future__ import annotations

import base64
import hashlib
import hmac
import re
import secrets
import time
from typing import Optional

_EMAIL_RE = re.compile(r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+$")


def normalize_email(email: str) -> str:
    """Trim, lowercase, and validate an email address."""
    cleaned = (email or "").strip().lower()
    if not cleaned or len(cleaned) > 254 or not _EMAIL_RE.match(cleaned):
        raise ValueError("Please provide a valid email address.")
    return cleaned


def validate_password_strength(password: str) -> None:
    """Enforce baseline password length and character diversity."""
    if not password or len(password) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    if len(password) > 128:
        raise ValueError("Password must not exceed 128 characters.")
    has_letter = any(ch.isalpha() for ch in password)
    has_digit = any(ch.isdigit() for ch in password)
    if not (has_letter and has_digit):
        raise ValueError("Password must include at least one letter and one number.")


def hash_password(password: str) -> str:
    """Hash a password with per-user salt using scrypt."""
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=2**14,
        r=8,
        p=1,
        dklen=32,
    )
    salt_b64 = base64.urlsafe_b64encode(salt).decode("ascii")
    hash_b64 = base64.urlsafe_b64encode(digest).decode("ascii")
    return f"scrypt${salt_b64}${hash_b64}"


def verify_password(password: str, stored_hash: Optional[str]) -> bool:
    """Verify a plaintext password against a stored scrypt digest."""
    if not stored_hash or not password:
        return False
    parts = stored_hash.split("$")
    if len(parts) != 3 or parts[0] != "scrypt":
        return False
    try:
        salt = base64.urlsafe_b64decode(parts[1].encode("ascii"))
        expected = base64.urlsafe_b64decode(parts[2].encode("ascii"))
    except Exception:
        return False
    candidate = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=2**14,
        r=8,
        p=1,
        dklen=len(expected),
    )
    return hmac.compare_digest(candidate, expected)


def hash_verification_secret(raw_value: str, secret_key: str) -> str:
    """Compute keyed SHA-256 HMAC digest for OTP codes and email tokens."""
    return hmac.new(
        secret_key.encode("utf-8"),
        raw_value.strip().encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def generate_otp_and_token() -> tuple[str, str]:
    """Generate a cryptographically random 6-digit OTP and URL-safe verification token."""
    otp = f"{secrets.randbelow(1_000_000):06d}"
    token = secrets.token_urlsafe(32)
    return otp, token


def sign_oauth_state(secret_key: str, *, origin: str) -> str:
    """Create a timestamp-bound, HMAC-signed OAuth CSRF state parameter."""
    nonce = secrets.token_urlsafe(24)
    ts = str(int(time.time()))
    origin_b64 = base64.urlsafe_b64encode(origin.encode("utf-8")).decode("ascii")
    payload = f"{nonce}.{ts}.{origin_b64}"
    sig = hmac.new(
        secret_key.encode("utf-8"),
        payload.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return f"{payload}.{sig}"


def verify_oauth_state(
    state: Optional[str],
    cookie_state: Optional[str],
    secret_key: str,
    *,
    max_age_seconds: int = 600,
) -> Optional[str]:
    """
    Validate double-submit OAuth state cookie + HMAC signature + TTL.
    Returns encoded redirect origin if valid, otherwise None.
    """
    if not state or not cookie_state:
        return None
    if not hmac.compare_digest(state, cookie_state):
        return None
    parts = state.split(".")
    if len(parts) != 4:
        return None
    nonce, ts_raw, origin_b64, sig = parts
    payload = f"{nonce}.{ts_raw}.{origin_b64}"
    expected_sig = hmac.new(
        secret_key.encode("utf-8"),
        payload.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    if not hmac.compare_digest(sig, expected_sig):
        return None
    try:
        issued_at = int(ts_raw)
        now = int(time.time())
        if now - issued_at > max_age_seconds or issued_at > now + 60:
            return None
        return base64.urlsafe_b64decode(origin_b64.encode("ascii")).decode("utf-8")
    except Exception:
        return None
