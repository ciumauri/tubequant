from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

ProviderChoice = Literal["none", "stripe", "mercado_pago"]


class AdminPaymentRoutingResponse(BaseModel):
    pix_provider: ProviderChoice
    card_provider: ProviderChoice

    model_config = {"from_attributes": True}


class AdminPaymentRoutingUpdate(BaseModel):
    pix_provider: ProviderChoice | None = None
    card_provider: ProviderChoice | None = None
