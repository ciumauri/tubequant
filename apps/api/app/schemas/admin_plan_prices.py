"""Admin: preços mensais BRL dos planos starter / creator / pro."""

from __future__ import annotations

from decimal import Decimal

from pydantic import BaseModel, Field, field_validator

def _parse_price(v: str | Decimal) -> Decimal:
    if isinstance(v, Decimal):
        d = v
    else:
        s = str(v).strip().replace(",", ".")
        d = Decimal(s)
    if d <= 0:
        raise ValueError("O preço tem de ser maior que zero.")
    if d > Decimal("999999.99"):
        raise ValueError("Valor demasiado alto.")
    return d.quantize(Decimal("0.01"))


class AdminPlanPricesResponse(BaseModel):
    starter_price_brl: str = Field(..., description="Valor mensal Starter (ex.: 47.00)")
    creator_price_brl: str
    pro_price_brl: str


class AdminPlanPricesUpdate(BaseModel):
    starter_price_brl: str | None = None
    creator_price_brl: str | None = None
    pro_price_brl: str | None = None

    @field_validator("starter_price_brl", "creator_price_brl", "pro_price_brl", mode="before")
    @classmethod
    def empty_to_none(cls, v):  # noqa: ANN001
        if v is None:
            return None
        s = str(v).strip()
        return None if s == "" else s
