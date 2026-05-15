"""Webhook signature verification helper.

Standalone — does NOT need a NaulixClient. Use this in your webhook
handler regardless of whether you also use the SDK for outbound API
calls.

    from naulix import verify_webhook_signature

    @app.post("/webhooks/naulix")
    def handle():
        raw = request.get_data(as_text=True)
        sig = request.headers.get("Naulix-Signature", "")
        if not verify_webhook_signature(SECRET, signature_header=sig, body=raw):
            abort(401)
        event = json.loads(raw)
        ...
"""
from __future__ import annotations

import hashlib
import hmac
import time
from typing import Optional


def verify_webhook_signature(
    secret: str,
    *,
    signature_header: str,
    body: str,
    tolerance_s: int = 300,
    _now_unix: Optional[int] = None,
) -> bool:
    """Verify a NAULIX webhook signature.

    Args:
        secret:           The endpoint's signing secret (`whsec_...`).
        signature_header: The full `Naulix-Signature` header value
                          (e.g. `"t=1736884980,v1=abc..."`).
        body:             The exact raw request body bytes, decoded as
                          UTF-8. Re-serialising the parsed JSON will
                          NOT produce a matching signature.
        tolerance_s:      Reject signatures whose timestamp is more
                          than this many seconds away from now.
                          Default 5 min defeats replay attacks.

    Returns:
        True iff the signature is valid and the timestamp is fresh.
    """
    if not signature_header or not secret:
        return False
    parts: dict[str, str] = {}
    for chunk in signature_header.split(","):
        if "=" in chunk:
            k, v = chunk.split("=", 1)
            parts[k.strip()] = v.strip()
    ts, sig = parts.get("t"), parts.get("v1")
    if not ts or not sig:
        return False
    try:
        ts_i = int(ts)
    except ValueError:
        return False
    now_i = _now_unix if _now_unix is not None else int(time.time())
    if abs(now_i - ts_i) > tolerance_s:
        return False
    expected = hmac.new(
        secret.encode("utf-8"),
        f"{ts}.{body}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, sig)
