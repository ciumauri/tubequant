"""Validação de x-signature dos webhooks Mercado Pago (HMAC-SHA256)."""

from __future__ import annotations

import hashlib
import hmac


def _parse_kv_header(sig: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for part in (sig or "").split(","):
        p = part.strip()
        if "=" in p:
            k, v = p.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def verify_mercado_pago_x_signature(
    raw_body: bytes,
    x_signature: str | None,
    x_request_id: str | None,
    secret: str,
) -> bool:
    if not (secret and x_signature and x_request_id and raw_body):
        return False
    parsed = _parse_kv_header(x_signature)
    ts = parsed.get("ts", "")
    v1 = (parsed.get("v1", "") or "").lower()
    if not ts or not v1:
        return False
    try:
        import json

        body_json = json.loads(raw_body.decode("utf-8"))
    except Exception:
        return False
    raw_id = (body_json.get("data") or {}).get("id")
    if raw_id is None and isinstance(body_json.get("id"), (int, str, float)):
        raw_id = body_json.get("id")
    if raw_id is None:
        return False
    s = str(raw_id)
    data_id = s.lower() if any(c.isalpha() for c in s) else s
    manifest = f"id:{data_id};request-id:{x_request_id};ts:{ts};"
    h = hmac.new(
        key=secret.encode("utf-8"),
        msg=manifest.encode("utf-8"),
        digestmod=hashlib.sha256,
    )
    return hmac.compare_digest(h.hexdigest().lower(), v1)
