from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


class CommissionTier(BaseModel):
    sales_min_brl: float = Field(ge=0)
    sales_max_brl: float | None = Field(default=None)
    platform_fee_percent: float = Field(ge=0, le=100)


class AdminStripeSettingsResponse(BaseModel):
    stripe_mode: str

    stripe_live_publishable_key: str | None = None
    stripe_test_publishable_key: str | None = None

    live_secret_configured: bool = False
    test_secret_configured: bool = False
    live_webhook_secret_configured: bool = False
    test_webhook_secret_configured: bool = False

    commission_tiers: list[CommissionTier] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class AdminStripeSettingsUpdate(BaseModel):
    stripe_mode: Literal["live", "test"] | None = None

    stripe_live_publishable_key: str | None = None
    stripe_test_publishable_key: str | None = None

    stripe_live_secret: str | None = None
    stripe_test_secret: str | None = None
    stripe_live_webhook_secret: str | None = None
    stripe_test_webhook_secret: str | None = None

    commission_tiers: list[CommissionTier] | None = None

    @field_validator(
        "stripe_live_secret",
        "stripe_test_secret",
        "stripe_live_webhook_secret",
        "stripe_test_webhook_secret",
        mode="before",
    )
    @classmethod
    def empty_string_to_none(cls, v: Any) -> Any:
        if v is None:
            return None
        if isinstance(v, str) and v.strip() == "":
            return ""
        return v


def default_commission_tiers() -> list[dict[str, Any]]:
    return [
        {"sales_min_brl": 0, "sales_max_brl": 10_000, "platform_fee_percent": 18},
        {"sales_min_brl": 10_000, "sales_max_brl": 50_000, "platform_fee_percent": 12},
        {"sales_min_brl": 50_000, "sales_max_brl": None, "platform_fee_percent": 7},
    ]
