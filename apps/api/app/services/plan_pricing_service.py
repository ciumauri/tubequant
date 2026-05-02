"""Preços dos planos na BD (platform_plan_prices) com valores por defeito alinhados ao legado."""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy.orm import Session

from app.models.platform_plan_prices import PlatformPlanPrices
from app.models.user import SubscriptionPlan
from app.schemas.admin_plan_prices import AdminPlanPricesResponse, AdminPlanPricesUpdate, _parse_price

ROW_ID = 1

DEFAULT_PLAN_PRICES_BRL: dict[str, Decimal] = {
    SubscriptionPlan.STARTER.value: Decimal("47.00"),
    SubscriptionPlan.CREATOR.value: Decimal("97.00"),
    SubscriptionPlan.PRO.value: Decimal("197.00"),
}

# Anual: cobrança equivalente a 10 mensalidades (2 meses grátis vs 12); alinhado à landing/UI.
MONTHS_CHARGED_FOR_YEAR_ANNUAL = 10


def default_plan_prices_cents() -> dict[str, int]:
    """Centavos BRL para uso sem sessão BD (ex.: Stripe só com env)."""
    return {
        k: int((v * 100).quantize(Decimal("1")))
        for k, v in DEFAULT_PLAN_PRICES_BRL.items()
    }


class PlanPricingService:
    def __init__(self, db: Session):
        self.db = db

    def _ensure_row(self) -> PlatformPlanPrices:
        row = self.db.get(PlatformPlanPrices, ROW_ID)
        if row is None:
            row = PlatformPlanPrices(
                id=ROW_ID,
                starter_price_brl=DEFAULT_PLAN_PRICES_BRL["starter"],
                creator_price_brl=DEFAULT_PLAN_PRICES_BRL["creator"],
                pro_price_brl=DEFAULT_PLAN_PRICES_BRL["pro"],
            )
            self.db.add(row)
            self.db.commit()
            self.db.refresh(row)
        return row

    def get_prices_brl(self) -> dict[str, Decimal]:
        r = self._ensure_row()
        return {
            "starter": Decimal(str(r.starter_price_brl)),
            "creator": Decimal(str(r.creator_price_brl)),
            "pro": Decimal(str(r.pro_price_brl)),
        }

    def get_prices_cents(self) -> dict[str, int]:
        brl = self.get_prices_brl()
        return {k: int((v * 100).quantize(Decimal("1"))) for k, v in brl.items()}

    def price_brl_for_plan(self, plan_lower: str) -> Decimal:
        key = (plan_lower or "").strip().lower()
        prices = self.get_prices_brl()
        if key not in prices:
            raise ValueError(f"Plano inválido: {plan_lower}")
        return prices[key]

    def price_brl_for_plan_and_interval(self, plan_lower: str, billing_interval: str) -> Decimal:
        """Preço cobrado: mensal (base admin) ou anual (10× mensal)."""
        base = self.price_brl_for_plan(plan_lower)
        iv = (billing_interval or "month").strip().lower()
        if iv == "month":
            return base
        if iv == "year":
            return (base * Decimal(MONTHS_CHARGED_FOR_YEAR_ANNUAL)).quantize(Decimal("0.01"))
        raise ValueError("Intervalo de faturação inválido. Use 'month' ou 'year'.")

    def get_admin_response(self) -> AdminPlanPricesResponse:
        p = self.get_prices_brl()
        return AdminPlanPricesResponse(
            starter_price_brl=f"{p['starter']:.2f}",
            creator_price_brl=f"{p['creator']:.2f}",
            pro_price_brl=f"{p['pro']:.2f}",
        )

    def update(self, data: AdminPlanPricesUpdate) -> AdminPlanPricesResponse:
        row = self._ensure_row()
        payload = data.model_dump(exclude_unset=True)
        if "starter_price_brl" in payload and payload["starter_price_brl"] is not None:
            row.starter_price_brl = _parse_price(payload["starter_price_brl"])
        if "creator_price_brl" in payload and payload["creator_price_brl"] is not None:
            row.creator_price_brl = _parse_price(payload["creator_price_brl"])
        if "pro_price_brl" in payload and payload["pro_price_brl"] is not None:
            row.pro_price_brl = _parse_price(payload["pro_price_brl"])
        if not payload:
            return self.get_admin_response()
        self.db.add(row)
        self.db.commit()
        self.db.refresh(row)
        return self.get_admin_response()
