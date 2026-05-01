from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

GatewayName = Literal["stripe", "mercado_pago"]


class CheckoutMethodInfo(BaseModel):
    enabled: bool
    provider: GatewayName | None = None
    display_name: str = ""


class StripePublicSnippet(BaseModel):
    publishable_key: str = ""


class MercadoPagoPublicSnippet(BaseModel):
    public_key: str = ""


class PlanPricesBrlPublic(BaseModel):
    """Valores mensais em BRL (string com duas casas, ex. 47.00). Editáveis no admin."""

    starter: str = "47.00"
    creator: str = "97.00"
    pro: str = "197.00"


class PublicCheckoutConfigResponse(BaseModel):
    pix: CheckoutMethodInfo
    card: CheckoutMethodInfo
    stripe: StripePublicSnippet = Field(default_factory=StripePublicSnippet)
    mercado_pago: MercadoPagoPublicSnippet = Field(default_factory=MercadoPagoPublicSnippet)
    plan_prices_brl: PlanPricesBrlPublic = Field(default_factory=PlanPricesBrlPublic)
