import hashlib
import hmac
import json
from typing import Any

X_EVENT_TYPE = "X-Event-Type"
X_SIGNATURE = "X-Signature"


# --- Stable JSON serialization for signing ---
def dumps_stable_json(data: Any) -> str:
    """
    Dump JSON with stable ordering and no extra whitespace for signing.
    """
    return json.dumps(data, separators=(",", ":"), sort_keys=True)


# --- Signature helpers ---
def sign_payload(secret: str, body: str) -> str:
    """
    Returns signature header value: 'sha256=<hex>' for the given body string.
    """
    digest = hmac.new(secret.encode(), body.encode(), hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def verify_signature(secret: str, body: str, signature: str) -> bool:
    """
    Verifies that the signature matches the body using the secret.
    Accepts header value format: 'sha256=<hex>'
    """
    expected = sign_payload(secret, body)
    return hmac.compare_digest(signature, expected)


# This file now only re-exports helpers for pipedream integration.
