"""Configuração global Mercado Pago (admin)."""

from sqlalchemy import Column, DateTime, Integer, String, Text, func

from app.core.database import Base


class PlatformMercadoPagoSettings(Base):
    """Linha única (id=1). mp_mode: 'production' | 'test'."""

    __tablename__ = "platform_mercado_pago_settings"

    id = Column(Integer, primary_key=True)

    mp_mode = Column(String(12), nullable=False, default="test")

    production_public_key = Column(Text, nullable=True)
    production_access_token_encrypted = Column(Text, nullable=True)
    production_webhook_secret_encrypted = Column(Text, nullable=True)

    test_public_key = Column(Text, nullable=True)
    test_access_token_encrypted = Column(Text, nullable=True)
    test_webhook_secret_encrypted = Column(Text, nullable=True)

    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
