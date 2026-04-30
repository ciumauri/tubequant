"""Verificação de PaymentIntent na API Stripe."""

from __future__ import annotations

from decimal import Decimal

import httpx

STRIPE_PI_RETRIEVE = "https://api.stripe.com/v1/payment_intents/{}"


def verify_stripe_payment_intent_for_order(
    secret_key: str,
    payment_intent_id: str,
    expected_total_brl: Decimal,
    timeout_s: float = 30.0,
) -> None:
    if not str(payment_intent_id or "").strip():
        raise ValueError("Falta o identificador do pagamento (Stripe).")

    url = STRIPE_PI_RETRIEVE.format(str(payment_intent_id).strip())
    with httpx.Client(timeout=timeout_s) as client:
        r = client.get(url, headers={"Authorization": f"Bearer {secret_key}"})
    try:
        data = r.json() if r.content else {}
    except Exception as exc:
        raise ValueError("Resposta inválida da Stripe ao verificar o pagamento.") from exc

    if r.status_code == 404:
        raise ValueError("Pagamento Stripe não encontrado.")
    if r.status_code >= 400:
        err = data.get("error") if isinstance(data, dict) else None
        msg = err.get("message") if isinstance(err, dict) else None
        raise ValueError(msg or str(data) or f"Stripe HTTP {r.status_code}")

    status = (data.get("status") or "").lower()
    if status not in ("succeeded", "processing", "requires_capture"):
        if status in ("canceled", "requires_payment_method", "payment_failed"):
            raise ValueError("O pagamento no cartão não foi concluído. Tente novamente.")
        raise ValueError(
            f"O pagamento Stripe ainda não foi finalizado (estado: {status or 'desconhecido'})."
        )

    expected_cents = int((Decimal(str(expected_total_brl)) * 100).quantize(Decimal("1")))
    try:
        amount = int(data.get("amount", 0))
    except (TypeError, ValueError) as e:
        raise ValueError("Resposta inválida da Stripe (montante).") from e
    if amount != expected_cents:
        raise ValueError("O valor pago na Stripe não confere com o total esperado.")


def get_stripe_payment_intent(secret_key: str, payment_intent_id: str, timeout_s: float = 30.0) -> dict:
    url = STRIPE_PI_RETRIEVE.format(str(payment_intent_id).strip())
    with httpx.Client(timeout=timeout_s) as client:
        r = client.get(url, headers={"Authorization": f"Bearer {secret_key}"})
    try:
        data = r.json() if r.content else {}
    except Exception as exc:
        raise ValueError("Resposta inválida da Stripe.") from exc
    if r.status_code >= 400:
        err = data.get("error") if isinstance(data, dict) else None
        msg = err.get("message") if isinstance(err, dict) else None
        raise ValueError(msg or f"Stripe HTTP {r.status_code}")
    if not isinstance(data, dict) or "id" not in data:
        raise ValueError("Resposta inválida do PaymentIntent.")
    return data
