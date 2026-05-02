"""Lista paginada de todas as sessões de billing (admin) com join ao email do utilizador."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.models.billing_checkout_session import BillingCheckoutSession
from app.models.user import User
from app.schemas.admin_payment_ledger import AdminPaymentLedgerItem


def _channel_label(checkout_channel: str | None) -> str:
    if not (checkout_channel or "").strip():
        return "—"
    ch = checkout_channel.strip().lower()
    labels = {
        "pix": "PIX (Mercado Pago)",
        "mercado_pago_card": "Cartão (Mercado Pago)",
        "stripe_payment_intent": "Cartão (Stripe)",
        "stripe_checkout": "Assinatura (Stripe)",
    }
    return labels.get(ch, checkout_channel or "—")


def _gateway(checkout_channel: str | None) -> tuple[str, str]:
    ch = (checkout_channel or "").strip().lower()
    if ch in ("pix", "mercado_pago_card"):
        return "mercado_pago", "Mercado Pago"
    if ch in ("stripe_payment_intent", "stripe_checkout"):
        return "stripe", "Stripe"
    return "unknown", "—"


def _apply_ledger_filters(
    stmt: Select,
    *,
    payment_status: str | None,
    search_email: str | None,
    date_from: datetime | None,
    date_to: datetime | None,
) -> Select:
    if payment_status and payment_status.strip().lower() in ("fulfilled", "pending"):
        stmt = stmt.where(BillingCheckoutSession.status == payment_status.strip().lower())
    if search_email and search_email.strip():
        term = f"%{search_email.strip().lower()}%"
        stmt = stmt.where(func.lower(User.email).like(term))
    if date_from is not None:
        stmt = stmt.where(BillingCheckoutSession.created_at >= date_from)
    if date_to is not None:
        stmt = stmt.where(BillingCheckoutSession.created_at <= date_to)
    return stmt


def list_payment_ledger(
    db: Session,
    *,
    skip: int = 0,
    limit: int = 50,
    payment_status: str | None = None,
    search_email: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
) -> tuple[list[AdminPaymentLedgerItem], int]:
    """
    Todas as linhas de billing_checkout_sessions (inclui PIX, cartão MP, Stripe Checkout, PI).
    """
    count_stmt = (
        select(func.count())
        .select_from(BillingCheckoutSession)
        .join(User, BillingCheckoutSession.user_id == User.id)
        .where(User.deleted_at.is_(None))
    )
    count_stmt = _apply_ledger_filters(
        count_stmt,
        payment_status=payment_status,
        search_email=search_email,
        date_from=date_from,
        date_to=date_to,
    )
    total = int(db.scalar(count_stmt) or 0)

    data_stmt: Select = (
        select(BillingCheckoutSession, User.email)
        .join(User, BillingCheckoutSession.user_id == User.id)
        .where(User.deleted_at.is_(None))
    )
    data_stmt = _apply_ledger_filters(
        data_stmt,
        payment_status=payment_status,
        search_email=search_email,
        date_from=date_from,
        date_to=date_to,
    )
    data_stmt = data_stmt.order_by(BillingCheckoutSession.created_at.desc()).offset(skip).limit(limit)
    rows = db.execute(data_stmt).all()

    items: list[AdminPaymentLedgerItem] = []
    for row in rows:
        s: BillingCheckoutSession = row[0]
        email: str = row[1]
        gw, gw_label = _gateway(s.checkout_channel)
        amt = Decimal(str(s.expected_amount_brl)).quantize(Decimal("0.01"))
        items.append(
            AdminPaymentLedgerItem(
                session_id=s.id,
                user_id=s.user_id,
                user_email=email,
                plan_name=s.plan_name,
                amount_brl=f"{amt:.2f}",
                status=s.status or "pending",
                checkout_channel=s.checkout_channel,
                channel_label=_channel_label(s.checkout_channel),
                gateway=gw,
                gateway_label=gw_label,
                mercado_pago_payment_id=s.mercado_pago_payment_id,
                stripe_payment_intent_id=s.stripe_payment_intent_id,
                stripe_checkout_session_id=s.stripe_checkout_session_id,
                created_at=s.created_at,
                updated_at=s.updated_at,
            )
        )
    return items, total
