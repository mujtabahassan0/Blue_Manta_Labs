import hashlib
import hmac
import json
from datetime import datetime, timezone
from typing import Any, Union

# --- Pydantic config for event schemas ---
try:
    from pydantic import ConfigDict
except ImportError:
    ConfigDict = None

if ConfigDict is not None:
    MODEL_CONFIG = ConfigDict(extra="forbid")
else:
    MODEL_CONFIG = type("Config", (), {"extra": "forbid"})


# --- UTC timestamp enforcement helper ---
def ensure_utc(dt: datetime) -> datetime:
    """
    Ensure a datetime is timezone-aware and in UTC.
    """
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


# --- JSON/HMAC helpers ---
X_EVENT_TYPE = "X-Event-Type"
X_SIGNATURE = "X-Signature"

PAYLOAD_VERSION = 1


def dumps_stable_json(data: Any) -> str:
    return json.dumps(data, separators=(",", ":"), sort_keys=True)


def _hex_digest(secret: str, body: str) -> str:
    return hmac.new(secret.encode(), body.encode(), hashlib.sha256).hexdigest()


def sign_payload(secret: str, body: str) -> str:
    return f"sha256={_hex_digest(secret, body)}"


def verify_signature(secret: str, body: str, signature: str) -> bool:
    sig_hex = signature.split("=", 1)[-1]
    return hmac.compare_digest(sig_hex, _hex_digest(secret, body))


def build_signed_body(payload_model, secret: str):
    body = dumps_stable_json(payload_model.model_dump())
    signature = sign_payload(secret, body)
    return body, signature
