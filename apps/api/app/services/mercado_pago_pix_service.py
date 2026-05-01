"""Criação de pagamento PIX via REST Mercado Pago v1."""

from __future__ import annotations

import re
import uuid
from decimal import Decimal

import httpx

from app.core.config import settings
from app.services.mercado_pago_user_messages import format_mercado_pago_api_error_body

MP_PAYMENTS_URL = "https://api.mercadopago.com/v1/payments"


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
    timeout_s: float = 30.0,
) -> dict:
    amount = float(Decimal(str(transaction_amount)).quantize(Decimal("0.01")))
    if amount <= 0:
        raise ValueError("Valor inválido")

    id_type = (identification_type or "").strip().upper()
    id_num = re.sub(r"\D", "", (identification_number or "").strip())
    if id_type not in ("CPF", "CNPJ"):
        raise ValueError("Tipo de documento do pagador inválido (use CPF ou CNPJ).")
    if not id_num:
        raise ValueError("Documento do pagador (CPF/CNPJ) em falta.")

    fn = ((payer_first_name or "").strip()[:50] or "Cliente")
    ln = ((payer_last_name or "").strip()[:50] or ".")
    payer_obj: dict = {
        "email": payer_email.strip(),
        "first_name": fn,
        "last_name": ln,
        "identification": {"type": id_type, "number": id_num},
    }
    # CPF → pessoa física; CNPJ → pessoa jurídica (evita rejeição na API).
    if id_type == "CPF":
        payer_obj["entity_type"] = "individual"
    else:
        payer_obj["entity_type"] = "association"

    payload: dict = {
        "transaction_amount": amount,
        "description": (description or "TubeQuant — assinatura").strip()[:240],
        "payment_method_id": "pix",
        "payer": payer_obj,
        "external_reference": (external_reference or str(uuid.uuid4())).strip()[:256],
    }

    base = (settings.api_public_base_url or "").strip().rstrip("/")
    if base:
        payload["notification_url"] = f"{base}/api/webhooks/mercadopago"
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
        "X-Idempotency-Key": str(uuid.uuid4()),
    }

    with httpx.Client(timeout=timeout_s) as client:
        r = client.post(MP_PAYMENTS_URL, json=payload, headers=headers)

    try:
        data = r.json()
    except Exception as exc:
        raise ValueError(f"Resposta inválida do Mercado Pago (HTTP {r.status_code})") from exc

    if r.status_code >= 400:
        msg = format_mercado_pago_api_error_body(
            data if isinstance(data, dict) else {},
            status_code=r.status_code,
            fallback_body=r.text,
        )
        raise ValueError(msg)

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
