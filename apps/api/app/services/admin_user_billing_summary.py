"""Agregados de billing_checkout_sessions para o painel admin (lista de utilizadores)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import Select, case, func, select
from sqlalchemy.orm import Session

from app.models.billing_checkout_session import BillingCheckoutSession
from app.models.user import SubscriptionPlan, User
from app.schemas.user import AdminUserResponse


@dataclass(frozen=True)
class UserBillingSummary:
    sessions_total: int
    fulfilled_count: int
    last_fulfilled_at: datetime | None


def billing_summaries_by_user_ids(db: Session, user_ids: list[UUID]) -> dict[UUID, UserBillingSummary]:
    if not user_ids:
        return {}
    stmt: Select[tuple] = (
        select(
            BillingCheckoutSession.user_id,
            func.count().label("sessions_total"),
            func.sum(case((BillingCheckoutSession.status == "fulfilled", 1), else_=0)).label("fulfilled_count"),
            func.max(
                case(
                    (BillingCheckoutSession.status == "fulfilled", BillingCheckoutSession.updated_at),
                    else_=None,
                )
            ).label("last_fulfilled_at"),
        )
        .where(BillingCheckoutSession.user_id.in_(user_ids))
        .group_by(BillingCheckoutSession.user_id)
    )
    out: dict[UUID, UserBillingSummary] = {}
    for row in db.execute(stmt).all():
        uid, total, fulfilled, last_at = row[0], int(row[1] or 0), int(row[2] or 0), row[3]
        out[uid] = UserBillingSummary(
            sessions_total=total,
            fulfilled_count=fulfilled,
            last_fulfilled_at=last_at,
        )
    return out


def build_admin_user_response(user: User, summary: UserBillingSummary | None) -> AdminUserResponse:
    now = datetime.now(timezone.utc)
    plan_key = (user.subscription_plan or SubscriptionPlan.STARTER.value).strip().lower()
    trial_active = bool(
        user.trial_ends_at is not None
        and user.trial_ends_at > now
        and plan_key == SubscriptionPlan.STARTER.value
    )
    return AdminUserResponse(
        id=user.id,
        email=user.email,
        role=user.role,
        subscription_plan=user.subscription_plan or SubscriptionPlan.STARTER.value,
        trial_ends_at=user.trial_ends_at,
        trial_active=trial_active,
        billing_sessions_total=summary.sessions_total if summary else 0,
        billing_fulfilled_count=summary.fulfilled_count if summary else 0,
        last_fulfilled_payment_at=summary.last_fulfilled_at if summary else None,
        created_at=user.created_at,
    )
