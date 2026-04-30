"""Webhooks Mercado Pago e Stripe (PaymentIntent / PIX / cartão) para conclusão de billing."""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import re
import time
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.services.billing_checkout_fulfillment import (
    try_fulfill_mercadopago_payment,
    try_fulfill_stripe_payment_intent,
)
from app.services.mercado_pago_settings_service import MercadoPagoSettingsService
from app.services.mercado_pago_webhook_sign import verify_mercado_pago_x_signature
from app.services.stripe_settings_service import StripeSettingsService

log = logging.getLogger(__name__)
router = APIRouter(tags=["webhooks"])


def _stripe_pi_webhook_secret(db: Session) -> str:
    creds = StripeSettingsService(db).get_active_credentials() or {}
    w = (str(creds.get("webhook_secret") or "")).strip()
    if w:
        return w
    return (settings.stripe_webhook_secret or "").strip()


def _stripe_check_sig(body: bytes, sig: str, secret: str) -> bool:
    parts: dict[str, str] = {}
    for p in (sig or "").split(","):
        p = p.strip()
        if "=" in p:
            a, b = p.split("=", 1)
            parts[a] = b
    t = parts.get("t", "")
    v1e = (parts or {}).get("v1", "")
    if not t or not v1e or not body or not secret:
        return False
    try:
        if abs(int(time.time()) - int(t)) > 300 and not settings.debug:
            return False
    except (TypeError, ValueError):
        if not settings.debug:
            return False
    pre = t + "." + body.decode("utf-8", errors="replace")
    m = hmac.new(secret.encode("utf-8"), pre.encode("utf-8"), hashlib.sha256).hexdigest()
    return hmac.compare_digest(m, v1e)


@router.get("/mercadopago")
def mercadopago_get(
    db: Session = Depends(get_db),
    topic: str | None = None,
    payment_id_query: str | None = Query(None, alias="id"),
):
    """IPN legado Mercado Pago: GET com ``?topic=payment&id=<payment_id>``."""
    t = (topic or "").strip().lower()
    if t == "payment" and (payment_id_query or "").strip():
        try:
            pay_id = int(str(payment_id_query).strip())
        except (TypeError, ValueError):
            log.warning("mercadopago IPN GET: id inválido: %r", payment_id_query)
            return {"ok": False, "fulfilled": False, "message": "id inválido"}
        log.info("mercadopago IPN GET topic=payment id=%s", pay_id)
        fulfilled = try_fulfill_mercadopago_payment(db, pay_id)
        return {"ok": True, "fulfilled": fulfilled}
    return {"status": "ok"}


@router.post("/mercadopago")
async def mercadopago_post(
    request: Request,
    db: Session = Depends(get_db),
    x_signature: str | None = Header(default=None, alias="x-signature"),
    x_request_id: str | None = Header(default=None, alias="x-request-id"),
):
    raw = await request.body()
    creds = MercadoPagoSettingsService(db).get_active_credentials() or {}
    wsec = (str(creds.get("webhook_secret") or "") or "").strip()
    if wsec and x_request_id and x_signature:
        if not verify_mercado_pago_x_signature(
            raw,
            x_signature,
            str(x_request_id),
            wsec,
        ):
            log.warning(
                "mercadopago webhook: assinatura inválida (verifique o segredo no painel e o mesmo ambiente test/prod)"
            )
            if not settings.debug:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Assinatura de webhook inválida",
                )
    elif wsec and not (x_request_id and x_signature) and not settings.debug:
        log.debug("mercadopago webhook: segredo configurado mas sem x-signature/x-request-id — continua")

    j: dict[str, Any] = {}
    if raw:
        try:
            j = json.loads(raw) if raw else {}
        except Exception as exc:
            log.warning("mercadopago webhook JSON inválido (tentando regex): %s", exc)
            m = re.search(rb'"id"\s*:\s*"?(\d+)"?', raw)
            if m:
                pay_id = int(m.group(1))
                log.info("mercadopago webhook (raw regex) payment_id=%s", pay_id)
                f = try_fulfill_mercadopago_payment(db, pay_id)
                return {"ok": True, "fulfilled": f, "parsed": "regex"}
            return {"ok": True, "fulfilled": False, "message": "payload inválido/sem id"}

    data = j.get("data")
    rid: Any = (data or {}).get("id") if isinstance(data, dict) else None
    if rid is None and isinstance(j, dict) and (j or {}).get("id") is not None:
        rid = (j or {}).get("id")
    if rid is None and isinstance(j, dict):
        res = j.get("resource")
        if isinstance(res, str):
            m = re.search(r"/payments/(\d+)", res)
            if m:
                rid = m.group(1)
    if rid is None:
        qp = request.query_params or {}
        for qk in ("id", "data_id", "data.id"):
            if qp.get(qk):
                try:
                    rid = int(str(qp.get(qk)))
                    break
                except (TypeError, ValueError):
                    continue
    try:
        pay_id = int(rid) if rid is not None else None
    except (TypeError, ValueError):
        pay_id = None
    if not pay_id:
        log.warning(
            "mercadopago webhook POST: não foi possível obter id do pagamento (body/query). "
            "Tamanho do body: %s. Query: %s",
            len(raw or b""),
            dict(request.query_params) if request.query_params else {},
        )
        return {"ok": True, "fulfilled": False, "message": "sem data.id"}
    log.info("mercadopago webhook POST payment_id=%s", pay_id)
    f = try_fulfill_mercadopago_payment(db, int(pay_id))
    if not f:
        log.info("mercadopago webhook: payment_id=%s não concluiu (ver logs de fulfillment)", pay_id)
    return {"ok": True, "fulfilled": f}


@router.get("/stripe")
def stripe_get():
    return {"status": "ok"}


@router.post("/stripe")
async def stripe_post(
    request: Request,
    db: Session = Depends(get_db),
    stripe_sig: str | None = Header(default=None, alias="Stripe-Signature"),
):
    """Eventos Stripe com PaymentIntent (ex.: ``payment_intent.succeeded``) para billing avulso."""
    if not (stripe_sig or "").strip():
        raise HTTPException(status_code=400, detail="Falta Stripe-Signature")
    body = await request.body()
    wsec = _stripe_pi_webhook_secret(db)
    if wsec and not _stripe_check_sig(body, str(stripe_sig or ""), wsec):
        if not settings.debug:
            raise HTTPException(status_code=400, detail="Assinatura Stripe inválida")
    j = json.loads(body) if body else {}
    typ = (j or {}).get("type") or ""
    d = (j or {}).get("data") or {}
    o = d.get("object") if isinstance(d, dict) else None
    pi: str | None = None
    if isinstance(o, dict) and str((o or {}).get("id", "")).startswith("pi_"):
        pi = o.get("id")
    if not pi and typ.startswith("charge.") and isinstance(o, dict):
        pi0 = o.get("payment_intent")
        if pi0 and str(pi0).startswith("pi_"):
            pi = str(pi0)
    if not pi:
        return {"ok": True, "fulfilled": False, "type": str(typ)}
    f = try_fulfill_stripe_payment_intent(db, str(pi))
    return {"ok": True, "fulfilled": f, "type": str(typ)}
