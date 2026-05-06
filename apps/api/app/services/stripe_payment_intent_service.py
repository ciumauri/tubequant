"""Criação de PaymentIntent na API Stripe (cartão / métodos automáticos)."""

from __future__ import annotations

from decimal import Decimal

import httpx

STRIPE_PI_URL = "https://api.stripe.com/v1/payment_intents"


def create_payment_intent(
    secret_key: str,
    *,
    transaction_amount: Decimal,
    receipt_email: str | None = None,
    metadata: dict[str, str] | None = None,
    timeout_s: float = 30.0,
) -> dict[str, str]:
    cents = int((Decimal(str(transaction_amount)) * 100).quantize(Decimal("1")))
    if cents < 50:
        raise ValueError("Valor mínimo para Stripe: R$ 0,50")

    data: dict[str, str] = {
        "amount": str(cents),
        "currency": "brl",
        "automatic_payment_methods[enabled]": "true",
    }
    if receipt_email:
        data["receipt_email"] = receipt_email.strip()
    if metadata:
        for k, v in metadata.items():
            if k and v is not None and str(v).strip():
                data[f"metadata[{k}]"] = str(v)[:500]

    headers = {
        "Authorization": f"Bearer {secret_key}",
        "Content-Type": "application/x-www-form-urlencoded",
    }

    with httpx.Client(timeout=timeout_s) as client:
        r = client.post(STRIPE_PI_URL, data=data, headers=headers)

    try:
        out = r.json()
    except Exception as exc:
        raise ValueError(f"Resposta inválida da Stripe (HTTP {r.status_code})") from exc

    if r.status_code >= 400:
        err = out.get("error") if isinstance(out.get("error"), dict) else {}
        msg = err.get("message") if isinstance(err, dict) else None
        raise ValueError(msg or out.get("message") or r.text or f"Stripe HTTP {r.status_code}")

    cid = out.get("client_secret")
    pid = out.get("id")
    if not cid or not pid:
        raise ValueError("Stripe não devolveu client_secret")

    return {"client_secret": str(cid), "payment_intent_id": str(pid)}
