from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, field_validator


class AdminMercadoPagoSettingsResponse(BaseModel):
    mp_mode: str

    production_public_key: str | None = None
    test_public_key: str | None = None

    production_access_token_configured: bool = False
    test_access_token_configured: bool = False
    production_webhook_secret_configured: bool = False
    test_webhook_secret_configured: bool = False

    model_config = {"from_attributes": True}


class AdminMercadoPagoSettingsUpdate(BaseModel):
    mp_mode: Literal["production", "test"] | None = None

    production_public_key: str | None = None
    test_public_key: str | None = None

    production_access_token: str | None = None
    test_access_token: str | None = None
    production_webhook_secret: str | None = None
    test_webhook_secret: str | None = None

    @field_validator(
        "production_access_token",
        "test_access_token",
        "production_webhook_secret",
        "test_webhook_secret",
        mode="before",
    )
    @classmethod
    def empty_string_passthrough(cls, v: Any) -> Any:
        if v is None:
            return None
        if isinstance(v, str) and v.strip() == "":
            return ""
        return v
