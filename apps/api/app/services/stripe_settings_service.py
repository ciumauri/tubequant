from __future__ import annotations

import json
from typing import Any

from sqlalchemy.orm import Session

from app.core.secret_crypto import decrypt_secret, encrypt_secret
from app.models.platform_stripe_settings import PlatformStripeSettings
from app.schemas.admin_stripe import (
    AdminStripeSettingsResponse,
    AdminStripeSettingsUpdate,
    CommissionTier,
    default_commission_tiers,
)

ROW_ID = 1


def _parse_tiers(raw: str | None) -> list[CommissionTier]:
    if not raw or not raw.strip():
        return [CommissionTier.model_validate(t) for t in default_commission_tiers()]
    try:
        data = json.loads(raw)
        if not isinstance(data, list) or len(data) == 0:
            return [CommissionTier.model_validate(t) for t in default_commission_tiers()]
        return [CommissionTier.model_validate(x) for x in data]
    except Exception:
        return [CommissionTier.model_validate(t) for t in default_commission_tiers()]


class StripeSettingsService:
    def __init__(self, db: Session):
        self.db = db

    def _get_row(self) -> PlatformStripeSettings:
        row = self.db.get(PlatformStripeSettings, ROW_ID)
        if row is None:
            row = PlatformStripeSettings(
                id=ROW_ID,
                stripe_mode="test",
                commission_tiers_json=json.dumps(default_commission_tiers()),
            )
            self.db.add(row)
            self.db.commit()
            self.db.refresh(row)
        return row

    def get_webhook_secret(self) -> str | None:
        """Segredo do webhook do modo ativo (sem exigir secret key configurada)."""
        row = self._get_row()
        mode = (row.stripe_mode or "test").lower()
        if mode == "live":
            return decrypt_secret(row.stripe_live_webhook_secret_encrypted)
        return decrypt_secret(row.stripe_test_webhook_secret_encrypted)

    def get_public_response(self) -> AdminStripeSettingsResponse:
        row = self._get_row()
        tiers = _parse_tiers(row.commission_tiers_json)
        return AdminStripeSettingsResponse(
            stripe_mode=row.stripe_mode or "test",
            stripe_live_publishable_key=row.stripe_live_publishable_key,
            stripe_test_publishable_key=row.stripe_test_publishable_key,
            live_secret_configured=bool(row.stripe_live_secret_encrypted),
            test_secret_configured=bool(row.stripe_test_secret_encrypted),
            live_webhook_secret_configured=bool(row.stripe_live_webhook_secret_encrypted),
            test_webhook_secret_configured=bool(row.stripe_test_webhook_secret_encrypted),
            commission_tiers=tiers,
        )

    def _apply_secret(
        self,
        field_encrypted: str,
        new_value: str | None,
        row: PlatformStripeSettings,
    ) -> None:
        if new_value is None:
            return
        if new_value == "":
            setattr(row, field_encrypted, None)
            return
        setattr(row, field_encrypted, encrypt_secret(new_value))

    def update(self, data: AdminStripeSettingsUpdate) -> AdminStripeSettingsResponse:
        row = self._get_row()
        payload = data.model_dump(exclude_unset=True)

        if "stripe_mode" in payload and payload["stripe_mode"] is not None:
            row.stripe_mode = payload["stripe_mode"]

        if "stripe_live_publishable_key" in payload:
            v = payload["stripe_live_publishable_key"]
            row.stripe_live_publishable_key = None if v is None else (str(v).strip() or None)
        if "stripe_test_publishable_key" in payload:
            v = payload["stripe_test_publishable_key"]
            row.stripe_test_publishable_key = None if v is None else (str(v).strip() or None)

        self._apply_secret("stripe_live_secret_encrypted", payload.get("stripe_live_secret"), row)
        self._apply_secret("stripe_test_secret_encrypted", payload.get("stripe_test_secret"), row)
        self._apply_secret(
            "stripe_live_webhook_secret_encrypted", payload.get("stripe_live_webhook_secret"), row
        )
        self._apply_secret(
            "stripe_test_webhook_secret_encrypted", payload.get("stripe_test_webhook_secret"), row
        )

        if "commission_tiers" in payload and payload["commission_tiers"] is not None:
            tiers = [t.model_dump() for t in data.commission_tiers or []]
            row.commission_tiers_json = json.dumps(tiers)

        self.db.add(row)
        self.db.commit()
        self.db.refresh(row)
        return self.get_public_response()

    def get_active_credentials(self) -> dict[str, Any] | None:
        row = self._get_row()
        mode = (row.stripe_mode or "test").lower()
        if mode == "live":
            sk = decrypt_secret(row.stripe_live_secret_encrypted)
            pk = row.stripe_live_publishable_key
            wh = decrypt_secret(row.stripe_live_webhook_secret_encrypted)
        else:
            sk = decrypt_secret(row.stripe_test_secret_encrypted)
            pk = row.stripe_test_publishable_key
            wh = decrypt_secret(row.stripe_test_webhook_secret_encrypted)
        if not sk or not pk:
            return None
        return {
            "mode": mode,
            "publishable_key": pk,
            "secret_key": sk,
            "webhook_secret": wh,
            "commission_tiers": [t.model_dump() for t in _parse_tiers(row.commission_tiers_json)],
        }
