from app.services.bridge_auth import sign_request, verify_request


SECRET = "test-secret-that-is-at-least-thirty-two-bytes"


def test_valid_signature_and_timestamp_are_accepted():
    body = b'{"property_id":"p-1"}'
    timestamp = "1700000000"
    signature = sign_request(SECRET, timestamp, body)
    assert verify_request(SECRET, timestamp, signature, body, now=1700000000)


def test_body_tampering_is_rejected():
    timestamp = "1700000000"
    signature = sign_request(SECRET, timestamp, b'{"property_id":"p-1"}')
    assert not verify_request(SECRET, timestamp, signature, b'{"property_id":"p-2"}', now=1700000000)


def test_expired_signature_is_rejected():
    timestamp = "1699999000"
    signature = sign_request(SECRET, timestamp, b"{}")
    assert not verify_request(SECRET, timestamp, signature, b"{}", now=1700000000)


def test_missing_or_weak_secret_is_rejected():
    assert not verify_request(None, "1700000000", "00", b"{}", now=1700000000)
    assert not verify_request("short", "1700000000", "00", b"{}", now=1700000000)


def test_malformed_signature_is_rejected():
    assert not verify_request(SECRET, "1700000000", "not-hex", b"{}", now=1700000000)
