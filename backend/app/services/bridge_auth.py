"""HMAC authentication helpers for internal service-to-service requests."""
import hashlib
import hmac
import time


def sign_request(secret: str, timestamp: str, body: bytes) -> str:
    return hmac.new(
        secret.encode("utf-8"),
        timestamp.encode("ascii") + b"." + body,
        hashlib.sha256,
    ).hexdigest()


def verify_request(
    secret: str | None,
    timestamp: str | None,
    signature: str | None,
    body: bytes,
    *,
    now: float | None = None,
    tolerance_seconds: int = 300,
) -> bool:
    if not secret or len(secret) < 32 or not timestamp or not signature:
        return False
    try:
        issued_at = int(timestamp)
        supplied = bytes.fromhex(signature)
    except (ValueError, TypeError):
        return False
    current = time.time() if now is None else now
    if abs(current - issued_at) > tolerance_seconds:
        return False
    expected = bytes.fromhex(sign_request(secret, timestamp, body))
    return hmac.compare_digest(expected, supplied)
