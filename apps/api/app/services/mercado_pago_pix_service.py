"""Criação de pagamento PIX via REST Mercado Pago v1."""

from __future__ import annotations

import logging
import re
import uuid
from decimal import Decimal
from typing import Optional
from urllib.parse import urlparse

import httpx

from app.core.config import settings
from app.services.mercado_pago_user_messages import format_mercado_pago_api_error_body

log = logging.getLogger(__name__)

MP_PAYMENTS_URL = "https://api.mercadopago.com/v1/payments"


def _mercadopago_notification_url(public_base: Optional[str]) -> Optional[str]:
    """
    Monta ``notification_url`` só se a base for publicamente utilizável.
    URLs locais (localhost, etc.) são omitidas — o Mercado Pago costuma **rejeitar** o POST do pagamento
    com ``notification_url`` apontando para o host de desenvolvimento.
    """
    raw = (public_base or "").strip().rstrip("/")
    if not raw:
        return None
    full = raw if "://" in raw else f"https://{raw}"
    try:
        p = urlparse(full)
    except Exception:
        return None
    host = (p.hostname or "").lower()
    if not host:
        return None
    if host in ("localhost", "127.0.0.1", "0.0.0.0", "::1") or host.endswith(".local"):
        log.info("PIX: omitindo notification_url (host não público: %s).", host)
        return None
    netloc = p.netloc
    if not netloc:
        return None
    scheme = (p.scheme or "https").lower()
    if scheme not in ("http", "https"):
        scheme = "https"
    base = f"{scheme}://{netloc}".rstrip("/")
    return f"{base}/api/webhooks/mercadopago"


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
    notification_base_url: str | None = None,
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

    payload: dict = {
        "transaction_amount": amount,
        "description": (description or "TubeQuant — assinatura").strip()[:240],
        "payment_method_id": "pix",
        "payer": payer_obj,
        "external_reference": (external_reference or str(uuid.uuid4())).strip()[:256],
    }

    merged_base = (notification_base_url or "").strip() or (settings.api_public_base_url or "").strip()
    notif = _mercadopago_notification_url(merged_base)
    if notif:
        payload["notification_url"] = notif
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
        log.warning(
            "Mercado Pago POST payments HTTP %s: %s",
            r.status_code,
            data if isinstance(data, dict) else (r.text[:1200] if r.text else ""),
        )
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
