"""
Stripe: criação de sessão de checkout e webhook para atualizar subscription_plan.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.api.dependencies import get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.models.user import User, SubscriptionPlan
from app.services.stripe_service import create_checkout_session
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/billing", tags=["billing"])


# ---------------------------------------------------------------------------
# Create Checkout Session (usuário logado)
# ---------------------------------------------------------------------------

class CreateCheckoutRequest(BaseModel):
    plan_name: str = Field(..., description="starter | creator | pro")


class CreateCheckoutResponse(BaseModel):
    url: str


@router.post("/create-checkout-session", response_model=CreateCheckoutResponse)
def post_create_checkout_session(
    body: CreateCheckoutRequest,
    current_user: User = Depends(get_current_user),
):
    """
    Cria uma sessão Stripe Checkout para o plano escolhido.
    Retorna a URL para redirecionar o usuário ao Stripe.
    """
    try:
        base = (getattr(settings, "frontend_origin", None) or "").strip() or "http://localhost:3001"
        success_url = f"{base.rstrip('/')}/dashboard?session_id={{CHECKOUT_SESSION_ID}}"
        cancel_url = f"{base.rstrip('/')}/dashboard/billing"

        url = create_checkout_session(
            user_id=str(current_user.id),
            plan_name=body.plan_name,
            success_url=success_url,
            cancel_url=cancel_url,
        )
        return CreateCheckoutResponse(url=url)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        logger.exception("Erro ao criar sessão Stripe")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Erro ao criar checkout")


# ---------------------------------------------------------------------------
# Webhook Stripe (sem auth JWT; validação por assinatura)
# ---------------------------------------------------------------------------

def _valid_plan(name: str) -> bool:
    if not name:
        return False
    return name.lower() in (SubscriptionPlan.STARTER.value, SubscriptionPlan.CREATOR.value, SubscriptionPlan.PRO.value)


@router.post("/webhook")
async def stripe_webhook(request: Request, db=Depends(get_db)):
    """
    Recebe eventos do Stripe. Processa checkout.session.completed:
    atualiza users.subscription_plan com o plan_name do metadata.
    """
    import stripe
    payload = await request.body()
    sig = request.headers.get("stripe-signature", "")
    secret = (settings.stripe_webhook_secret or "").strip()
    if not secret:
        logger.warning("STRIPE_WEBHOOK_SECRET não configurado; webhook ignorado")
        return {"received": True}

    try:
        event = stripe.Webhook.construct_event(payload, sig, secret)
    except ValueError as e:
        logger.warning("Webhook payload inválido: %s", e)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Payload inválido")
    except Exception as e:
        logger.warning("Webhook assinatura inválida: %s", e)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Assinatura inválida")

    if event.type != "checkout.session.completed":
        return {"received": True}

    session = event.data.object
    user_id = (session.get("metadata") or {}).get("user_id") or session.get("client_reference_id")
    plan_name = (session.get("metadata") or {}).get("plan_name") or ""
    if not user_id or not _valid_plan(plan_name):
        logger.warning("Webhook checkout.session.completed sem user_id ou plan_name válido: user_id=%s plan_name=%s", user_id, plan_name)
        return {"received": True}

    from uuid import UUID
    from sqlalchemy import update
    from app.models.user import User
    try:
        uid = UUID(user_id)
    except (ValueError, TypeError):
        logger.warning("Webhook user_id inválido: %s", user_id)
        return {"received": True}
    result = db.execute(
        update(User).where(User.id == uid).values(subscription_plan=plan_name.lower())
    )
    db.commit()
    if result.rowcount:
        logger.info("Plano atualizado: user_id=%s plan=%s", user_id, plan_name)
    return {"received": True}
