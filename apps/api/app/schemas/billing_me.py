"""Estado da assinatura + histórico de tentativas de pagamento (sessões de billing)."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class SubscriptionStateResponse(BaseModel):
    plan: str = Field(..., description="starter | creator | pro | enterprise")
    trial_ends_at: datetime | None = None
    trial_active: bool = False
    launch_slots_max: int = Field(..., description="Máx. de lançamentos ativos permitidos pelo plano")


class BillingPaymentHistoryItem(BaseModel):
    id: UUID
    plan_name: str
    amount_brl: str
    status: str
    checkout_channel: str | None = None
    channel_label: str = Field(default="", description="Texto curto para UI")
    mercado_pago_payment_id: str | None = None
    stripe_payment_intent_id: str | None = None
    stripe_checkout_session_id: str | None = None
    created_at: datetime
    updated_at: datetime | None = None


class BillingMeResponse(BaseModel):
    subscription: SubscriptionStateResponse
    payments: list[BillingPaymentHistoryItem]
