"""Sessão de checkout para billing (PIX MP, Stripe PaymentIntent) — uma linha por tentativa."""

import uuid

from sqlalchemy import Column, DateTime, ForeignKey, Numeric, String, func
from app.core.database import Base
from app.core.db_compat import CompatUUID


class BillingCheckoutSession(Base):
    __tablename__ = "billing_checkout_sessions"

    id = Column(CompatUUID(), primary_key=True, default=uuid.uuid4)
    user_id = Column(CompatUUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    plan_name = Column(String(32), nullable=False)
    expected_amount_brl = Column(Numeric(12, 2), nullable=False)
    status = Column(String(20), nullable=False, default="pending")
    mercado_pago_payment_id = Column(String(32), nullable=True)
    stripe_payment_intent_id = Column(String(80), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
