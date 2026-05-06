"""Checkout de planos (PIX / cartão MP / Stripe PI) — metadata para webhooks."""

from __future__ import annotations

from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.utils.br_documents import parse_cpf_or_cnpj

BillingInterval = Literal["month", "year"]


class MercadoPagoPixPlanPaymentCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    plan_name: str = Field(..., description="starter | creator | pro")
    transaction_amount: Decimal = Field(gt=Decimal("0"), description="Valor em BRL (deve bater com o plano)")
    payer_email: EmailStr
    payer_full_name: str = Field(
        ...,
        min_length=2,
        max_length=200,
        description="Nome do pagador (como no checkout photo-events / MP).",
    )
    payer_tax_id: str = Field(
        ...,
        min_length=11,
        max_length=32,
        description="CPF ou CNPJ, com ou sem máscara.",
    )
    description: str | None = Field(None, max_length=240)
    billing_interval: BillingInterval = Field(
        default="month",
        description="month = mensalidade base; year = 10× mensal (anual com desconto).",
    )

    @field_validator("transaction_amount", mode="before")
    @classmethod
    def normalize_transaction_amount(cls, v: object) -> object:
        if isinstance(v, str):
            return v.strip().replace(" ", "").replace(",", ".")
        return v

    @field_validator("payer_full_name")
    @classmethod
    def validate_full_name(cls, v: str) -> str:
        s = (v or "").strip()
        if len(s) < 2:
            raise ValueError("Informe o nome do pagador.")
        return s

    @field_validator("payer_tax_id")
    @classmethod
    def validate_tax_id(cls, v: str) -> str:
        _kind, digits = parse_cpf_or_cnpj(v)
        return digits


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
    billing_interval: BillingInterval = "month"


class MercadoPagoCardPlanPaymentResponse(BaseModel):
    payment_id: int
    status: str
    checkout_session_id: UUID


class StripePaymentIntentPlanCreate(BaseModel):
    plan_name: str
    transaction_amount: Decimal = Field(gt=Decimal("0"))
    payer_email: EmailStr | None = None
    billing_interval: BillingInterval = "month"


class StripePaymentIntentPlanResponse(BaseModel):
    client_secret: str
    payment_intent_id: str
    publishable_key: str
    checkout_session_id: UUID


class BillingCheckoutPollResponse(BaseModel):
    status: str
    subscription_plan: str | None = None
    error: str | None = None
