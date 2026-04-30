from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.core.secret_crypto import decrypt_secret, encrypt_secret
from app.models.platform_mercado_pago_settings import PlatformMercadoPagoSettings
from app.schemas.admin_mercado_pago import AdminMercadoPagoSettingsResponse, AdminMercadoPagoSettingsUpdate

ROW_ID = 1


class MercadoPagoSettingsService:
    def __init__(self, db: Session):
        self.db = db

    def _get_row(self) -> PlatformMercadoPagoSettings:
        row = self.db.get(PlatformMercadoPagoSettings, ROW_ID)
        if row is None:
            row = PlatformMercadoPagoSettings(id=ROW_ID, mp_mode="test")
            self.db.add(row)
            self.db.commit()
            self.db.refresh(row)
        return row

    def get_public_response(self) -> AdminMercadoPagoSettingsResponse:
        row = self._get_row()
        return AdminMercadoPagoSettingsResponse(
            mp_mode=row.mp_mode or "test",
            production_public_key=row.production_public_key,
            test_public_key=row.test_public_key,
            production_access_token_configured=bool(row.production_access_token_encrypted),
            test_access_token_configured=bool(row.test_access_token_encrypted),
            production_webhook_secret_configured=bool(row.production_webhook_secret_encrypted),
            test_webhook_secret_configured=bool(row.test_webhook_secret_encrypted),
        )

    def _apply_secret(
        self,
        field_name: str,
        new_value: str | None,
        row: PlatformMercadoPagoSettings,
    ) -> None:
        if new_value is None:
            return
        if new_value == "":
            setattr(row, field_name, None)
            return
        setattr(row, field_name, encrypt_secret(new_value))

    def update(self, data: AdminMercadoPagoSettingsUpdate) -> AdminMercadoPagoSettingsResponse:
        row = self._get_row()
        payload = data.model_dump(exclude_unset=True)

        if "mp_mode" in payload and payload["mp_mode"] is not None:
            row.mp_mode = payload["mp_mode"]

        if "production_public_key" in payload:
            v = payload["production_public_key"]
            row.production_public_key = None if v is None else (str(v).strip() or None)
        if "test_public_key" in payload:
            v = payload["test_public_key"]
            row.test_public_key = None if v is None else (str(v).strip() or None)

        self._apply_secret("production_access_token_encrypted", payload.get("production_access_token"), row)
        self._apply_secret("test_access_token_encrypted", payload.get("test_access_token"), row)
        self._apply_secret("production_webhook_secret_encrypted", payload.get("production_webhook_secret"), row)
        self._apply_secret("test_webhook_secret_encrypted", payload.get("test_webhook_secret"), row)

        self.db.add(row)
        self.db.commit()
        self.db.refresh(row)
        return self.get_public_response()

    def get_active_credentials(self) -> dict[str, Any] | None:
        row = self._get_row()
        mode = (row.mp_mode or "test").lower()
        if mode == "production":
            at = decrypt_secret(row.production_access_token_encrypted)
            pk = row.production_public_key
            wh = decrypt_secret(row.production_webhook_secret_encrypted)
        else:
            at = decrypt_secret(row.test_access_token_encrypted)
            pk = row.test_public_key
            wh = decrypt_secret(row.test_webhook_secret_encrypted)
        if not at or not pk:
            return None
        return {
            "mode": mode,
            "public_key": pk,
            "access_token": at,
            "webhook_secret": wh,
        }
