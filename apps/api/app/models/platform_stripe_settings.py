"""Configuração global Stripe (admin): chaves live/test, modo ativo."""

from sqlalchemy import Column, DateTime, Integer, String, Text, func

from app.core.database import Base


class PlatformStripeSettings(Base):
    """
    Linha única (id=1). Segredos cifrados (Fernet).
    stripe_mode: 'live' | 'test'
    """

    __tablename__ = "platform_stripe_settings"

    id = Column(Integer, primary_key=True)

    stripe_mode = Column(String(8), nullable=False, default="test")

    stripe_live_publishable_key = Column(Text, nullable=True)
    stripe_live_secret_encrypted = Column(Text, nullable=True)
    stripe_live_webhook_secret_encrypted = Column(Text, nullable=True)

    stripe_test_publishable_key = Column(Text, nullable=True)
    stripe_test_secret_encrypted = Column(Text, nullable=True)
    stripe_test_webhook_secret_encrypted = Column(Text, nullable=True)

    commission_tiers_json = Column(Text, nullable=True)

    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
