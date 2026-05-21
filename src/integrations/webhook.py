"""HMAC-SHA256 signing helpers for outbound webhooks.

Mitigates the consensus-flagged Critical finding in `watcher.py:152`
(unsigned webhook delivery). All AgentForge webhook senders must use
`sign_payload` and receivers must verify with `verify_signature`.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import time
from typing import Any


def sign_payload(secret: str, body: bytes | str, timestamp: int | None = None) -> dict[str, str]:
    """Return headers to attach to the webhook request.

    Format mirrors GitHub's webhook scheme but with an explicit timestamp
    to defend against replay attacks.
    """
    if isinstance(body, str):
        body_bytes = body.encode("utf-8")
    else:
        body_bytes = body
    ts = str(timestamp if timestamp is not None else int(time.time()))
    msg = ts.encode("utf-8") + b"." + body_bytes
    sig = hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()
    return {
        "X-AgentForge-Timestamp": ts,
        "X-AgentForge-Signature": f"sha256={sig}",
    }


def verify_signature(
    secret: str,
    body: bytes | str,
    timestamp: str,
    signature: str,
    tolerance_seconds: int = 300,
) -> bool:
    """Constant-time signature verification with replay protection."""
    try:
        ts_int = int(timestamp)
    except ValueError:
        return False
    if abs(time.time() - ts_int) > tolerance_seconds:
        return False
    if isinstance(body, str):
        body_bytes = body.encode("utf-8")
    else:
        body_bytes = body
    msg = timestamp.encode("utf-8") + b"." + body_bytes
    expected = "sha256=" + hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


def encode_body(payload: Any) -> bytes:
    """JSON-encode a payload deterministically for signing."""
    return json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
