from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.platform_payment_routing import PlatformPaymentRouting
from app.schemas.checkout_config import (
    CheckoutMethodInfo,
    GatewayName,
    MercadoPagoPublicSnippet,
    PlanPricesBrlPublic,
    PublicCheckoutConfigResponse,
    StripePublicSnippet,
)
from app.schemas.payment_routing import AdminPaymentRoutingResponse, AdminPaymentRoutingUpdate
from app.services.mercado_pago_settings_service import MercadoPagoSettingsService
from app.services.plan_pricing_service import PlanPricingService
from app.services.stripe_settings_service import StripeSettingsService

ROW_ID = 1

_STRING_TO_VALID = frozenset({"mercado_pago", "stripe"})

_DISPLAY = {
    "mercado_pago": "Mercado Pago",
    "stripe": "Stripe",
}


def _info(enabled: bool, key: str | None) -> CheckoutMethodInfo:
    if not enabled or not key or key == "none":
        return CheckoutMethodInfo(enabled=False, provider=None, display_name="Não disponível")
    if key not in _STRING_TO_VALID:
        return CheckoutMethodInfo(enabled=False, provider=None, display_name="Não disponível")
    prov: GatewayName = "stripe" if key == "stripe" else "mercado_pago"
    return CheckoutMethodInfo(
        enabled=True,
        provider=prov,
        display_name=_DISPLAY.get(key, key),
    )


class PaymentRoutingService:
    def __init__(self, db: Session):
        self.db = db

    def _get_row(self) -> PlatformPaymentRouting:
        row = self.db.get(PlatformPaymentRouting, ROW_ID)
        if row is None:
            row = PlatformPaymentRouting(id=ROW_ID, pix_provider="mercado_pago", card_provider="stripe")
            self.db.add(row)
            self.db.commit()
            self.db.refresh(row)
        return row

    def get_admin_response(self) -> AdminPaymentRoutingResponse:
        row = self._get_row()
        return AdminPaymentRoutingResponse(
            pix_provider=row.pix_provider,  # type: ignore[arg-type]
            card_provider=row.card_provider,  # type: ignore[arg-type]
        )

    def update(self, data: AdminPaymentRoutingUpdate) -> AdminPaymentRoutingResponse:
        row = self._get_row()
        p = data.model_dump(exclude_unset=True)
        if "pix_provider" in p and p["pix_provider"] is not None:
            row.pix_provider = p["pix_provider"]
        if "card_provider" in p and p["card_provider"] is not None:
            row.card_provider = p["card_provider"]
        self.db.add(row)
        self.db.commit()
        self.db.refresh(row)
        return self.get_admin_response()

    def get_public_config(self) -> PublicCheckoutConfigResponse:
        row = self._get_row()
        px = (row.pix_provider or "none").lower()
        cd = (row.card_provider or "none").lower()
        pix_on = px in _STRING_TO_VALID
        card_on = cd in _STRING_TO_VALID

        mp_needed = (pix_on and px == "mercado_pago") or (card_on and cd == "mercado_pago")
        st_needed = (pix_on and px == "stripe") or (card_on and cd == "stripe")

        stripe_snip = StripePublicSnippet()
        mp_snip = MercadoPagoPublicSnippet()

        if st_needed:
            s = StripeSettingsService(self.db).get_public_response()
            if (s.stripe_mode or "test") == "live":
                stripe_snip.publishable_key = s.stripe_live_publishable_key or ""
            else:
                stripe_snip.publishable_key = s.stripe_test_publishable_key or ""

        if mp_needed:
            m = MercadoPagoSettingsService(self.db).get_public_response()
            if (m.mp_mode or "test") == "production":
                mp_snip.public_key = m.production_public_key or ""
            else:
                mp_snip.public_key = m.test_public_key or ""

        pp = PlanPricingService(self.db).get_prices_brl()
        plan_prices = PlanPricesBrlPublic(
            starter=f"{pp['starter']:.2f}",
            creator=f"{pp['creator']:.2f}",
            pro=f"{pp['pro']:.2f}",
        )

        return PublicCheckoutConfigResponse(
            pix=_info(pix_on, row.pix_provider),
            card=_info(card_on, row.card_provider),
            stripe=stripe_snip,
            mercado_pago=mp_snip,
            plan_prices_brl=plan_prices,
        )
