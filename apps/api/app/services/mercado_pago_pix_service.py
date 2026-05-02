"""Criação de pagamento PIX via REST Mercado Pago v1.

Sem ``notification_url`` no corpo (alinhado ao photo-events). Em caso de HTTP 500
``internal_error``, o MP recomenda novo pedido com **outra** ``X-Idempotency-Key``
e enviar o ``x-request-id`` da resposta ao suporte.
"""

from __future__ import annotations

import logging
import re
import time
import unicodedata
import uuid
from decimal import ROUND_HALF_UP, Decimal

import httpx

from app.services.mercado_pago_transport import (
    MP_TRANSPORT_ATTEMPTS,
    MercadoPagoTransportError,
    mercado_pago_http_timeout,
    mercado_pago_transport_backoff_s,
)
from app.services.mercado_pago_user_messages import format_mercado_pago_api_error_body

log = logging.getLogger(__name__)

MP_PAYMENTS_URL = "https://api.mercadopago.com/v1/payments"


def _mp_safe_text(value: str, max_len: int) -> str:
    """Normaliza texto para evitar caracteres raros que alguns endpoints MP tratam mal."""
    s = unicodedata.normalize("NFKC", value or "")
    s = (
        s.replace("\u2014", "-")
        .replace("\u2013", "-")
        .replace("\u00a0", " ")
        .strip()
    )
    return s[:max_len]


def create_pix_payment(
    access_token: str,
    *,
    transaction_amount: Decimal,
    payer_email: str,
    payer_first_name: str,
    payer_last_name: str,
    identification_type: str,
    identification_number: str,
    description: str | None = None,
    external_reference: str | None = None,
    timeout_s: float = 45.0,
) -> dict:
    amount_dec = Decimal(str(transaction_amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    amount = float(amount_dec)
    if amount <= 0:
        raise ValueError("Valor inválido")

    id_type = (identification_type or "").strip().upper()
    id_num = re.sub(r"\D", "", (identification_number or "").strip())
    if id_type not in ("CPF", "CNPJ"):
        raise ValueError("Tipo de documento do pagador inválido (use CPF ou CNPJ).")
    if not id_num:
        raise ValueError("Documento do pagador (CPF/CNPJ) em falta.")

    desc = _mp_safe_text(description or "TubeQuant - assinatura", 240)

    payload = {
        "transaction_amount": amount,
        "description": desc,
        "payment_method_id": "pix",
        "payer": {
            "email": _mp_safe_text(payer_email.strip(), 254),
            "first_name": _mp_safe_text((payer_first_name or "").strip()[:50] or "Cliente", 50),
            "last_name": _mp_safe_text((payer_last_name or "").strip()[:50] or ".", 50),
            "identification": {"type": id_type, "number": str(id_num)},
        },
        "external_reference": (external_reference or str(uuid.uuid4())).strip()[:256],
    }

    data: dict | None = None
    r: httpx.Response | None = None

    with httpx.Client(timeout=mercado_pago_http_timeout(read_s=timeout_s)) as client:
        for attempt in range(MP_TRANSPORT_ATTEMPTS):
            headers = {
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json",
                "Accept": "application/json",
                "User-Agent": "TubeQuant-API/1.0",
                "X-Idempotency-Key": str(uuid.uuid4()),
            }
            try:
                r = client.post(MP_PAYMENTS_URL, json=payload, headers=headers)
            except httpx.RequestError as e:
                log.warning(
                    "Mercado Pago POST payments rede (tentativa %s/%s): %s",
                    attempt + 1,
                    MP_TRANSPORT_ATTEMPTS,
                    e,
                )
                if attempt < MP_TRANSPORT_ATTEMPTS - 1:
                    time.sleep(mercado_pago_transport_backoff_s(attempt))
                    continue
                raise MercadoPagoTransportError(cause=e) from e
            try:
                data = r.json() if r.content else {}
            except Exception:
                data = {}

            req_id = r.headers.get("x-request-id") or r.headers.get("X-Request-Id") or ""

            if r.status_code < 400:
                break

            log.warning(
                "Mercado Pago POST payments HTTP %s (tentativa %s/%s) x-request-id=%s corpo=%s",
                r.status_code,
                attempt + 1,
                2,
                req_id,
                data if isinstance(data, dict) else (r.text[:800] if r.text else ""),
            )

            if r.status_code >= 500 and attempt == 0:
                time.sleep(0.45)
                continue

            msg = format_mercado_pago_api_error_body(
                data if isinstance(data, dict) else {},
                status_code=r.status_code,
                fallback_body=r.text or "",
            )
            raise ValueError(msg)

    assert data is not None and r is not None and r.status_code < 400

    pid = data.get("id")
    status = (data.get("status") or "pending").lower()
    poi = data.get("point_of_interaction") or {}
    td = poi.get("transaction_data") or {}
    qr_code = td.get("qr_code") or ""
    qr_b64 = td.get("qr_code_base64") or ""

    if pid is None:
        raise ValueError("Resposta do Mercado Pago sem id de pagamento")

    return {
        "payment_id": int(pid),
        "status": status,
        "qr_code": qr_code,
        "qr_code_base64": qr_b64,
    }
