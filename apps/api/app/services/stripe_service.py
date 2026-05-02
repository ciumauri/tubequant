"""
Stripe Checkout: criação de sessão de assinatura.
Preços mensais vêm de ``platform_plan_prices`` (admin); sem BD usa defaults em ``plan_pricing_service``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Optional

import stripe

from app.core.config import settings

if TYPE_CHECKING:
    from sqlalchemy.orm import Session
from app.models.user import SubscriptionPlan
from app.services.plan_pricing_service import PlanPricingService, default_plan_prices_cents

PLAN_NAMES: dict[str, str] = {
    SubscriptionPlan.STARTER.value: "Starter",
    SubscriptionPlan.CREATOR.value: "Creator",
    SubscriptionPlan.PRO.value: "Pro",
}

# Legado / documentação: valores iniciais (runtime usa BD ou ``default_plan_prices_cents``).
PLAN_PRICE_CENTS: dict[str, int] = default_plan_prices_cents()


def _get_stripe_key(db: Optional["Session"] = None) -> Optional[str]:
    if db is not None:
        from app.services.stripe_settings_service import StripeSettingsService

        creds = StripeSettingsService(db).get_active_credentials()
        if creds and creds.get("secret_key"):
            return creds["secret_key"]
    return (settings.stripe_secret_key or "").strip() or None


def create_checkout_session(
    user_id: str,
    plan_name: str,
    success_url: str,
    cancel_url: str,
    db: Optional["Session"] = None,
    *,
    billing_checkout_session_id: str | None = None,
    billing_interval: str = "month",
) -> tuple[str, str]:
    """
    Cria uma sessão Stripe Checkout (subscription).
    Metadata: user_id, plan_name; opcionalmente billing_checkout_session_id (histórico interno).
    Retorna (url de checkout, id da sessão Stripe).
    """
    key = _get_stripe_key(db)
    if not key:
        raise ValueError("STRIPE_SECRET_KEY não configurada")

    stripe.api_key = key
    plan_lower = (plan_name or "").strip().lower()
    if plan_lower not in PLAN_NAMES:
        raise ValueError(f"Plano inválido: {plan_name}. Use: starter, creator, pro.")

    from decimal import Decimal

    if db is not None:
        ps = PlanPricingService(db)
        annual_brl = ps.price_brl_for_plan_and_interval(plan_lower, billing_interval)
        unit_amount = int((annual_brl * 100).quantize(Decimal("1")))
    else:
        monthly_cents = default_plan_prices_cents()[plan_lower]
        if (billing_interval or "month").strip().lower() == "year":
            unit_amount = monthly_cents * 10
        else:
            unit_amount = monthly_cents
    product_name = PLAN_NAMES.get(plan_lower, plan_name)

    iv = (billing_interval or "month").strip().lower()
    if iv == "year":
        recur = {"interval": "year"}
        desc = f"Assinatura anual do plano {product_name} (10× mensal — 2 meses grátis)."
    else:
        recur = {"interval": "month"}
        desc = f"Assinatura mensal do plano {product_name}."

    meta = {"user_id": user_id, "plan_name": plan_lower, "billing_interval": iv}
    if billing_checkout_session_id:
        meta["billing_checkout_session_id"] = str(billing_checkout_session_id).strip()

    session = stripe.checkout.Session.create(
        mode="subscription",
        client_reference_id=user_id,
        customer_email=None,  # Stripe pode pedir no checkout
        metadata=meta,
        line_items=[
            {
                "price_data": {
                    "currency": "brl",
                    "product_data": {
                        "name": f"TubeQuant — Plano {product_name}",
                        "description": desc,
                    },
                    "unit_amount": unit_amount,
                    "recurring": recur,
                },
                "quantity": 1,
            }
        ],
        success_url=success_url,
        cancel_url=cancel_url,
    )
    if not session.url:
        raise RuntimeError("Stripe não retornou URL de checkout")
    sid = getattr(session, "id", None)
    if not sid:
        raise RuntimeError("Stripe não devolveu id da sessão")
    return session.url, str(sid)
