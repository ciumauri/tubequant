"""Lista unificada de sessões de pagamento (admin) — fonte: billing_checkout_sessions."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class AdminPaymentLedgerItem(BaseModel):
    session_id: UUID
    user_id: UUID
    user_email: str
    plan_name: str
    amount_brl: str
    status: str
    checkout_channel: str | None = None
    channel_label: str = ""
    gateway: str = Field(..., description="mercado_pago | stripe | unknown")
    gateway_label: str = ""
    mercado_pago_payment_id: str | None = None
    stripe_payment_intent_id: str | None = None
    stripe_checkout_session_id: str | None = None
    created_at: datetime
    updated_at: datetime | None = None


class AdminPaymentLedgerResponse(BaseModel):
    items: list[AdminPaymentLedgerItem]
    total: int
    skip: int
    limit: int
