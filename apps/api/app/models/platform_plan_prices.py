"""Preços mensais dos planos de assinatura (Starter, Creator, Pro). Linha única id=1."""

from sqlalchemy import Column, DateTime, Integer, Numeric, func

from app.core.database import Base


class PlatformPlanPrices(Base):
    __tablename__ = "platform_plan_prices"

    id = Column(Integer, primary_key=True)
    starter_price_brl = Column(Numeric(12, 2), nullable=False)
    creator_price_brl = Column(Numeric(12, 2), nullable=False)
    pro_price_brl = Column(Numeric(12, 2), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
