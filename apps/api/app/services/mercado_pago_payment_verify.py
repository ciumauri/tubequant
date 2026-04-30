"""Leitura de pagamento na API Mercado Pago."""

from __future__ import annotations

from decimal import Decimal

import httpx

MP_PAYMENTS_URL = "https://api.mercadopago.com/v1/payments"


def _amount_matches(api_amount: object, expected: Decimal) -> bool:
    got = Decimal(str(api_amount or 0)).quantize(Decimal("0.01"))
    exp = Decimal(str(expected)).quantize(Decimal("0.01"))
    return abs(got - exp) <= Decimal("0.02")


def verify_mercado_pago_payment_for_order(
    access_token: str,
    payment_id: int,
    expected_total: Decimal,
    *,
    is_pix: bool,
    timeout_s: float = 30.0,
) -> None:
    headers = {"Authorization": f"Bearer {access_token}"}
    with httpx.Client(timeout=timeout_s) as client:
        r = client.get(f"{MP_PAYMENTS_URL}/{payment_id}", headers=headers)

    try:
        data = r.json() if r.content else {}
    except Exception as exc:
        raise ValueError("Resposta inválida do Mercado Pago ao verificar o pagamento.") from exc

    if r.status_code == 404:
        raise ValueError("Pagamento Mercado Pago não encontrado.")
    if r.status_code >= 400:
        msg = data.get("message") or data.get("error") or r.text
        raise ValueError(str(msg) or f"Erro ao verificar pagamento no Mercado Pago (HTTP {r.status_code}).")

    status = (data.get("status") or "").lower()
    if is_pix:
        if status not in ("approved",):
            raise ValueError(
                f"O PIX ainda não consta como pago no Mercado Pago (estado: {status or 'desconhecido'})."
            )
        pmi = (data.get("payment_method_id") or "").lower()
        if pmi != "pix":
            raise ValueError("O comprovativo não é um pagamento PIX.")
    else:
        if status not in ("approved", "authorized"):
            raise ValueError(
                f"O pagamento ainda não está aprovado no Mercado Pago (estado: {status or 'desconhecido'})."
            )

    if not _amount_matches(data.get("transaction_amount"), expected_total):
        raise ValueError("O valor pago no Mercado Pago não confere com o total esperado.")


def get_mercado_pago_payment(access_token: str, payment_id: int, timeout_s: float = 30.0) -> dict:
    headers = {"Authorization": f"Bearer {access_token}"}
    with httpx.Client(timeout=timeout_s) as client:
        r = client.get(f"{MP_PAYMENTS_URL}/{payment_id}", headers=headers)
    try:
        data = r.json() if r.content else {}
    except Exception as exc:
        raise ValueError("Resposta inválida do Mercado Pago.") from exc
    if r.status_code >= 400:
        msg = data.get("message") or data.get("error") or r.text
        raise ValueError(str(msg) or f"MP HTTP {r.status_code}")
    if not isinstance(data, dict) or "id" not in data:
        raise ValueError("Pagamento Mercado Pago inválido.")
    return data
