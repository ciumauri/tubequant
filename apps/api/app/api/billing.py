"""
Stripe Checkout (assinatura), config pública de gateways, PIX/cartão MP, PaymentIntent e webhooks.
"""

from __future__ import annotations

import logging
from decimal import Decimal
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.models.billing_checkout_session import BillingCheckoutSession
from app.models.user import User, SubscriptionPlan
from app.schemas.billing_checkout import (
    BillingCheckoutPollResponse,
    MercadoPagoCardPlanPaymentCreate,
    MercadoPagoCardPlanPaymentResponse,
    MercadoPagoPixPlanPaymentCreate,
    MercadoPagoPixPlanPaymentResponse,
    StripePaymentIntentPlanCreate,
    StripePaymentIntentPlanResponse,
)
from app.schemas.checkout_config import PublicCheckoutConfigResponse
from app.services.billing_checkout_fulfillment import (
    create_billing_checkout_session,
    try_fulfill_mercadopago_payment,
    try_fulfill_stripe_payment_intent,
)
from app.services.mercado_pago_card_service import create_card_payment as mp_create_card_payment
from app.services.mercado_pago_pix_service import create_pix_payment
from app.services.mercado_pago_transport import MercadoPagoTransportError
from app.services.mercado_pago_settings_service import MercadoPagoSettingsService
from app.services.mercado_pago_user_messages import friendly_mercado_pago_error
from app.services.payment_routing_service import PaymentRoutingService
from app.services.stripe_payment_intent_service import create_payment_intent as stripe_create_payment_intent
from app.services.stripe_service import create_checkout_session
from app.services.stripe_settings_service import StripeSettingsService
from app.utils.br_documents import mercado_pago_identification_from_digits, split_payer_name

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/billing", tags=["billing"])


def _stripe_checkout_webhook_secret(db: Session) -> str:
    w = StripeSettingsService(db).get_webhook_secret()
    if w and str(w).strip():
        return str(w).strip()
    return (settings.stripe_webhook_secret or "").strip()


def _stripe_publishable_key(db: Session) -> str:
    s = StripeSettingsService(db).get_public_response()
    if (s.stripe_mode or "test") == "live":
        return (s.stripe_live_publishable_key or "").strip()
    return (s.stripe_test_publishable_key or "").strip()


# ---------------------------------------------------------------------------
# Config pública (sem auth)
# ---------------------------------------------------------------------------


@router.get(
    "/payment-config",
    response_model=PublicCheckoutConfigResponse,
    summary="Config de pagamento (chaves publicáveis + encaminhamento)",
)
def get_payment_config(db: Session = Depends(get_db)):
    return PaymentRoutingService(db).get_public_config()


# ---------------------------------------------------------------------------
# Create Checkout Session (usuário logado) — Stripe Checkout assinatura
# ---------------------------------------------------------------------------


class CreateCheckoutRequest(BaseModel):
    plan_name: str = Field(..., description="starter | creator | pro")


class CreateCheckoutResponse(BaseModel):
    url: str


@router.post("/create-checkout-session", response_model=CreateCheckoutResponse)
def post_create_checkout_session(
    body: CreateCheckoutRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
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
            db=db,
        )
        return CreateCheckoutResponse(url=url)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception:
        logger.exception("Erro ao criar sessão Stripe")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Erro ao criar checkout")


# ---------------------------------------------------------------------------
# PIX / cartão Mercado Pago / Stripe PaymentIntent (plano)
# ---------------------------------------------------------------------------


@router.post(
    "/mercadopago/pix-payment",
    response_model=MercadoPagoPixPlanPaymentResponse,
    summary="Criar pagamento PIX (Mercado Pago) para um plano",
)
def post_mercadopago_pix_plan_payment(
    body: MercadoPagoPixPlanPaymentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cfg = PaymentRoutingService(db).get_public_config()
    if not cfg.pix.enabled or cfg.pix.provider != "mercado_pago":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="O PIX não está configurado para Mercado Pago no painel (Encaminhamento).",
        )

    creds = MercadoPagoSettingsService(db).get_active_credentials()
    if not creds or not creds.get("access_token"):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Mercado Pago não está configurado: falta access token (credencial de produção ou teste).",
        )

    try:
        session = create_billing_checkout_session(
            db,
            user_id=current_user.id,
            plan_name=body.plan_name,
            assert_total=body.transaction_amount,
        )
        ext_ref = str(session.id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e

    try:
        id_kind, id_digits = mercado_pago_identification_from_digits(body.payer_tax_id)
        first_name, last_name = split_payer_name(body.payer_full_name)
        raw = create_pix_payment(
            creds["access_token"],
            transaction_amount=body.transaction_amount,
            payer_email=str(body.payer_email),
            payer_first_name=first_name,
            payer_last_name=last_name,
            identification_type=id_kind,
            identification_number=id_digits,
            description=body.description,
            external_reference=ext_ref,
        )
    except MercadoPagoTransportError as e:
        db.rollback()
        logger.warning(
            "PIX Mercado Pago rede: %s",
            e.cause_exc if e.cause_exc is not None else e,
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(e),
        ) from e
    except httpx.RequestError as e:
        # Rede de segurança: falhas httpx devem ser 503, nunca 500 não tratado.
        db.rollback()
        logger.warning("PIX Mercado Pago rede (RequestError): %s", e)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(MercadoPagoTransportError(cause=e)),
        ) from e
    except ValueError as e:
        db.rollback()
        msg = str(e)
        logger.warning("PIX Mercado Pago recusado: %s", msg[:800])
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=friendly_mercado_pago_error(msg),
        ) from e

    s2 = db.get(BillingCheckoutSession, session.id)
    if s2 is not None:
        s2.mercado_pago_payment_id = str(int(raw["payment_id"]))
        db.add(s2)
    db.commit()

    return MercadoPagoPixPlanPaymentResponse(
        payment_id=raw["payment_id"],
        status=raw["status"],
        qr_code=raw["qr_code"],
        qr_code_base64=raw["qr_code_base64"],
        checkout_session_id=session.id,
    )


@router.post(
    "/mercadopago/card-payment",
    response_model=MercadoPagoCardPlanPaymentResponse,
    summary="Pagamento com cartão Mercado Pago (token do Brick) para um plano",
)
def post_mercadopago_card_plan_payment(
    body: MercadoPagoCardPlanPaymentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cfg = PaymentRoutingService(db).get_public_config()
    if not cfg.card.enabled or cfg.card.provider != "mercado_pago":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="O cartão não está configurado para Mercado Pago no painel (Encaminhamento).",
        )

    creds = MercadoPagoSettingsService(db).get_active_credentials()
    if not creds or not creds.get("access_token"):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Mercado Pago não está configurado: falta access token.",
        )

    try:
        session = create_billing_checkout_session(
            db,
            user_id=current_user.id,
            plan_name=body.plan_name,
            assert_total=body.transaction_amount,
        )
        ext_ref = str(session.id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e

    try:
        raw = mp_create_card_payment(
            creds["access_token"],
            token=body.token,
            transaction_amount=body.transaction_amount,
            payer_email=str(body.payer_email),
            payment_method_id=body.payment_method_id,
            issuer_id=body.issuer_id or "",
            installments=body.installments,
            external_reference=ext_ref,
        )
    except MercadoPagoTransportError as e:
        db.rollback()
        logger.warning(
            "Cartão Mercado Pago rede: %s",
            e.cause_exc if e.cause_exc is not None else e,
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(e),
        ) from e
    except httpx.RequestError as e:
        db.rollback()
        logger.warning("Cartão Mercado Pago rede (RequestError): %s", e)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(MercadoPagoTransportError(cause=e)),
        ) from e
    except ValueError as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=friendly_mercado_pago_error(str(e)),
        ) from e

    s2 = db.get(BillingCheckoutSession, session.id)
    if s2 is not None:
        s2.mercado_pago_payment_id = str(raw["payment_id"])
        db.add(s2)
    db.commit()

    return MercadoPagoCardPlanPaymentResponse(
        payment_id=int(raw["payment_id"]),
        status=str(raw["status"]),
        checkout_session_id=session.id,
    )


@router.post(
    "/stripe/payment-intent",
    response_model=StripePaymentIntentPlanResponse,
    summary="PaymentIntent Stripe (cartão com Elements) para um plano",
)
def post_stripe_payment_intent_plan(
    body: StripePaymentIntentPlanCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cfg = PaymentRoutingService(db).get_public_config()
    if not cfg.card.enabled or cfg.card.provider != "stripe":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="O cartão não está configurado para Stripe no painel (Encaminhamento).",
        )

    pk = _stripe_publishable_key(db)
    if not pk:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Stripe: falta chave publicável no modo ativo.",
        )

    creds = StripeSettingsService(db).get_active_credentials()
    if not creds or not creds.get("secret_key"):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Stripe: falta secret key no modo ativo.",
        )

    try:
        session = create_billing_checkout_session(
            db,
            user_id=current_user.id,
            plan_name=body.plan_name,
            assert_total=body.transaction_amount,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e

    meta = {
        "billing_checkout_session_id": str(session.id),
        "user_id": str(current_user.id),
        "plan_name": (body.plan_name or "").strip().lower(),
    }
    receipt = str(body.payer_email).strip() if body.payer_email else None

    try:
        pi = stripe_create_payment_intent(
            creds["secret_key"],
            transaction_amount=body.transaction_amount,
            receipt_email=receipt,
            metadata=meta,
        )
    except ValueError as e:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e

    s2 = db.get(BillingCheckoutSession, session.id)
    if s2 is not None and pi.get("payment_intent_id"):
        s2.stripe_payment_intent_id = str(pi["payment_intent_id"])
        db.add(s2)
    db.commit()

    return StripePaymentIntentPlanResponse(
        client_secret=pi["client_secret"],
        payment_intent_id=pi["payment_intent_id"],
        publishable_key=pk,
        checkout_session_id=session.id,
    )


@router.get(
    "/sessions/{session_id}/poll",
    response_model=BillingCheckoutPollResponse,
    summary="Estado da sessão de billing (polling após PIX/cartão)",
)
def get_billing_session_poll(
    session_id: UUID,
    response: Response,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"

    s = db.get(BillingCheckoutSession, session_id)
    if s is None or s.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sessão não encontrada")

    if s.status != "fulfilled":
        try:
            if s.mercado_pago_payment_id:
                try_fulfill_mercadopago_payment(db, int(str(s.mercado_pago_payment_id)))
            elif s.stripe_payment_intent_id:
                try_fulfill_stripe_payment_intent(db, str(s.stripe_payment_intent_id))
        except Exception:
            pass
        s = db.get(BillingCheckoutSession, session_id)
        if s is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sessão não encontrada")

    if s.status == "fulfilled":
        return BillingCheckoutPollResponse(status="fulfilled", subscription_plan=s.plan_name, error=None)
    return BillingCheckoutPollResponse(status=(s.status or "pending"), subscription_plan=None, error=None)


# ---------------------------------------------------------------------------
# Webhook Stripe Checkout (sem auth JWT; validação por assinatura)
# ---------------------------------------------------------------------------


def _valid_plan(name: str) -> bool:
    if not name:
        return False
    return name.lower() in (SubscriptionPlan.STARTER.value, SubscriptionPlan.CREATOR.value, SubscriptionPlan.PRO.value)


@router.post("/webhook")
async def stripe_webhook(request: Request, db: Session = Depends(get_db)):
    """
    Recebe eventos do Stripe. Processa checkout.session.completed:
    atualiza users.subscription_plan com o plan_name do metadata.
    """
    import stripe

    payload = await request.body()
    sig = request.headers.get("stripe-signature", "")
    secret = _stripe_checkout_webhook_secret(db)
    if not secret:
        logger.warning("Stripe webhook secret não configurado (BD nem env); webhook ignorado")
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
        logger.warning(
            "Webhook checkout.session.completed sem user_id ou plan_name válido: user_id=%s plan_name=%s",
            user_id,
            plan_name,
        )
        return {"received": True}

    from sqlalchemy import update

    try:
        uid = UUID(user_id)
    except (ValueError, TypeError):
        logger.warning("Webhook user_id inválido: %s", user_id)
        return {"received": True}
    result = db.execute(update(User).where(User.id == uid).values(subscription_plan=plan_name.lower()))
    db.commit()
    if result.rowcount:
        logger.info("Plano atualizado: user_id=%s plan=%s", user_id, plan_name)
    return {"received": True}
