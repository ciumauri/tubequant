"""Sessões de billing (plano) + conclusão via webhooks Mercado Pago / Stripe PI."""

from __future__ import annotations

import logging
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import update
from sqlalchemy.orm import Session

from app.models.billing_checkout_session import BillingCheckoutSession
from app.models.user import User
from app.services.mercado_pago_payment_verify import get_mercado_pago_payment, verify_mercado_pago_payment_for_order
from app.services.mercado_pago_settings_service import MercadoPagoSettingsService
from app.services.stripe_payment_intent_verify import get_stripe_payment_intent, verify_stripe_payment_intent_for_order
from app.services.plan_pricing_service import PlanPricingService
from app.services.stripe_settings_service import StripeSettingsService

log = logging.getLogger(__name__)


def create_billing_checkout_session(
    db: Session,
    *,
    user_id: UUID,
    plan_name: str,
    assert_total: Decimal,
    checkout_channel: str | None = None,
    billing_interval: str = "month",
) -> BillingCheckoutSession:
    plan_lower = (plan_name or "").strip().lower()
    expected = PlanPricingService(db).price_brl_for_plan_and_interval(plan_lower, billing_interval)
    if abs(Decimal(str(assert_total)).quantize(Decimal("0.01")) - expected) > Decimal("0.02"):
        raise ValueError("O valor não corresponde ao preço do plano. Atualize a página e tente de novo.")
    sid = uuid4()
    s = BillingCheckoutSession(
        id=sid,
        user_id=user_id,
        plan_name=plan_lower,
        expected_amount_brl=expected,
        status="pending",
        checkout_channel=(
            (checkout_channel.strip().lower()[:32]) if (checkout_channel or "").strip() else None
        ),
    )
    db.add(s)
    db.flush()
    return s


def _apply_plan_to_user(db: Session, session: BillingCheckoutSession) -> None:
    db.execute(
        update(User).where(User.id == session.user_id).values(subscription_plan=session.plan_name)
    )
    session.status = "fulfilled"
    db.add(session)
    db.commit()


def fulfill_billing_checkout_if_pending(db: Session, session_id: UUID) -> bool:
    """Cumpre a sessão (plano no utilizador + status). Idempotente se já fulfilled."""
    s = db.get(BillingCheckoutSession, session_id)
    if s is None:
        return False
    if s.status == "fulfilled":
        return True
    _apply_plan_to_user(db, s)
    return True


def try_fulfill_mercadopago_payment(db: Session, payment_id: int) -> bool:
    creds = MercadoPagoSettingsService(db).get_active_credentials()
    if not creds or not creds.get("access_token"):
        log.warning("MP fulfill %s: credenciais em falta", payment_id)
        return False
    try:
        data = get_mercado_pago_payment(creds["access_token"], payment_id)
    except ValueError as e:
        log.warning("MP fulfill %s: %s", payment_id, e)
        return False

    s = (
        db.query(BillingCheckoutSession)
        .filter(BillingCheckoutSession.mercado_pago_payment_id == str(payment_id))
        .first()
    )
    if not s:
        ext = str((data or {}).get("external_reference", "") or "").strip()
        if not ext:
            return False
        try:
            s = db.get(BillingCheckoutSession, UUID(ext))
        except Exception:
            s = None
    if s is None:
        return False
    if s.status == "fulfilled":
        return True
    stt = (data.get("status") or "").lower()
    if stt not in ("approved", "authorized"):
        return False
    pmi = (data.get("payment_method_id") or "").lower()
    is_pix = pmi == "pix"
    try:
        verify_mercado_pago_payment_for_order(
            creds["access_token"],
            payment_id,
            Decimal(str(s.expected_amount_brl)),
            is_pix=is_pix,
        )
    except ValueError as e:
        log.info("MP fulfill %s: verificação: %s", payment_id, e)
        return False
    if s.mercado_pago_payment_id in (None, ""):
        s.mercado_pago_payment_id = str(payment_id)
        db.add(s)
        db.commit()
    _apply_plan_to_user(db, s)
    return True


def try_fulfill_stripe_payment_intent(db: Session, payment_intent_id: str) -> bool:
    creds = StripeSettingsService(db).get_active_credentials()
    if not creds or not creds.get("secret_key"):
        return False
    data = get_stripe_payment_intent(creds["secret_key"], payment_intent_id)
    st = (data.get("status") or "").lower()
    if st not in ("succeeded", "processing", "requires_capture"):
        return False
    meta = data.get("metadata") or {}
    sid_s = (meta.get("billing_checkout_session_id") or "").strip() if isinstance(meta, dict) else ""
    s: BillingCheckoutSession | None = (
        db.query(BillingCheckoutSession)
        .filter(BillingCheckoutSession.stripe_payment_intent_id == payment_intent_id.strip())
        .first()
    )
    if not s and sid_s:
        try:
            s = db.get(BillingCheckoutSession, UUID(sid_s))
        except Exception:
            s = None
    if s is None:
        return False
    if s.status == "fulfilled":
        return True
    try:
        verify_stripe_payment_intent_for_order(
            creds["secret_key"],
            payment_intent_id.strip(),
            Decimal(str(s.expected_amount_brl)),
        )
    except ValueError as e:
        log.warning("Stripe fulfill verify: %s", e)
        return False
    if not s.stripe_payment_intent_id:
        s.stripe_payment_intent_id = payment_intent_id.strip()
        db.add(s)
        db.commit()
    _apply_plan_to_user(db, s)
    return True
