"""Checkout de planos (PIX / cartão MP / Stripe PI) — metadata para webhooks."""

from __future__ import annotations

from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field


class MercadoPagoPixPlanPaymentCreate(BaseModel):
    plan_name: str = Field(..., description="starter | creator | pro")
    transaction_amount: Decimal = Field(gt=Decimal("0"), description="Valor em BRL (deve bater com o plano)")
    payer_email: EmailStr
    description: str | None = Field(None, max_length=240)


class MercadoPagoPixPlanPaymentResponse(BaseModel):
    payment_id: int
    status: str
    qr_code: str = ""
    qr_code_base64: str = ""
    checkout_session_id: UUID


class MercadoPagoCardPlanPaymentCreate(BaseModel):
    token: str = Field(min_length=10)
    issuer_id: str = ""
    payment_method_id: str = Field(min_length=2)
    installments: int = Field(ge=1, le=24)
    plan_name: str
    transaction_amount: Decimal = Field(gt=Decimal("0"))
    payer_email: EmailStr


class MercadoPagoCardPlanPaymentResponse(BaseModel):
    payment_id: int
    status: str
    checkout_session_id: UUID


class StripePaymentIntentPlanCreate(BaseModel):
    plan_name: str
    transaction_amount: Decimal = Field(gt=Decimal("0"))
    payer_email: EmailStr | None = None


class StripePaymentIntentPlanResponse(BaseModel):
    client_secret: str
    payment_intent_id: str
    publishable_key: str
    checkout_session_id: UUID


class BillingCheckoutPollResponse(BaseModel):
    status: str
    subscription_plan: str | None = None
    error: str | None = None
