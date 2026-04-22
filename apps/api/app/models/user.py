import enum
import uuid

from sqlalchemy import Column, String, DateTime
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base
from app.core.db_compat import CompatUUID, role_enum_column


class UserRole(str, enum.Enum):
    USER = "USER"
    ADMIN = "ADMIN"


class SubscriptionPlan(str, enum.Enum):
    """Plano de assinatura. Starter inclui 7 dias grátis (trial_ends_at)."""
    STARTER = "starter"
    CREATOR = "creator"
    PRO = "pro"
    ENTERPRISE = "enterprise"


# Limite de lançamentos ativos (não arquivados) por plano
PLAN_LAUNCH_LIMITS: dict[str, int] = {
    SubscriptionPlan.STARTER.value:    1,
    SubscriptionPlan.CREATOR.value:    3,
    SubscriptionPlan.PRO.value:        10,
    SubscriptionPlan.ENTERPRISE.value: 999,
}

# RunPod refinaria de roteiro (chave da plataforma no admin): só Pro e Enterprise.
PLATFORM_SCRIPT_RUNPOD_PLANS: frozenset[str] = frozenset(
    {SubscriptionPlan.PRO.value, SubscriptionPlan.ENTERPRISE.value}
)


def subscription_allows_platform_script_runpod(plan: str | None) -> bool:
    p = (plan or "").strip().lower()
    return p in PLATFORM_SCRIPT_RUNPOD_PLANS


class User(Base):
    __tablename__ = "users"

    id = Column(CompatUUID(), primary_key=True, default=uuid.uuid4)
    email = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=True)  # null para usuários só Google
    role = role_enum_column(UserRole, pg_enum_name="userrole", default=UserRole.USER)

    # Assinatura: starter (7 dias grátis), pro, enterprise
    subscription_plan = Column(String(32), nullable=False, default=SubscriptionPlan.STARTER.value, server_default="starter")
    trial_ends_at = Column(DateTime(timezone=True), nullable=True)  # fim do período grátis (Starter)

    google_access_token = Column(String, nullable=True)
    google_refresh_token = Column(String, nullable=True)
    google_token_expires_at = Column(DateTime(timezone=True), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    deleted_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    content_plans = relationship("ContentPlan", back_populates="user", cascade="all, delete-orphan")
