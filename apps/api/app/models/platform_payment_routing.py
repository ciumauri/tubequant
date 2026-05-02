"""Encaminhamento PIX / cartão (none | stripe | mercado_pago). Linha única id=1."""

from sqlalchemy import Column, DateTime, Integer, String, func

from app.core.database import Base


class PlatformPaymentRouting(Base):
    __tablename__ = "platform_payment_routing"

    id = Column(Integer, primary_key=True)
    pix_provider = Column(String(20), nullable=False, default="mercado_pago")
    card_provider = Column(String(20), nullable=False, default="stripe")
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
