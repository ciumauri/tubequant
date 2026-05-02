"""
Caso de uso: **ProcessPayment** — início de pagamento de plano (Clean Architecture).

- **Stripe Checkout** (assinatura): ``create_stripe_subscription_checkout``
- **PIX Mercado Pago**: ``create_mercado_pago_pix_plan_payment``
- **Cartão Mercado Pago (Brick)**: ``create_mercado_pago_card_plan_payment``
- **Stripe PaymentIntent (Elements)**: ``create_stripe_payment_intent_for_plan``

A camada HTTP não conhece SDKs; exceções: ``ValidationError`` (400), ``ServiceUnavailableError`` (503).
A **liberação** de assinatura após confirmação (slot / plano) fica em
``billing_checkout_fulfillment`` e nos webhooks.
"""

from __future__ import annotations

import logging

import httpx
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.billing_checkout_session import BillingCheckoutSession
from app.models.user import User
from app.schemas.billing_checkout import (
    MercadoPagoCardPlanPaymentCreate,
    MercadoPagoCardPlanPaymentResponse,
    MercadoPagoPixPlanPaymentCreate,
    MercadoPagoPixPlanPaymentResponse,
    StripePaymentIntentPlanCreate,
    StripePaymentIntentPlanResponse,
)
from app.services.billing_checkout_fulfillment import create_billing_checkout_session
from app.services.mercado_pago_card_service import create_card_payment as mp_create_card_payment
from app.services.mercado_pago_pix_service import create_pix_payment
from app.services.mercado_pago_settings_service import MercadoPagoSettingsService
from app.services.mercado_pago_transport import MercadoPagoTransportError
from app.services.mercado_pago_user_messages import friendly_mercado_pago_error
from app.services.payment_routing_service import PaymentRoutingService
from app.services.plan_pricing_service import PlanPricingService
from app.services.stripe_payment_intent_service import create_payment_intent as stripe_create_payment_intent
from app.services.stripe_service import create_checkout_session
from app.services.stripe_settings_service import StripeSettingsService
from app.shared.exceptions import ServiceUnavailableError, ValidationError
from app.utils.br_documents import mercado_pago_identification_from_digits, split_payer_name

logger = logging.getLogger(__name__)


class ProcessPaymentUseCase:
    """Orquestra início de pagamento de plano sem acoplar FastAPI nem detalhes de SDK."""

    def __init__(self, db: Session):
        self._db = db

    def _stripe_publishable_key(self) -> str:
        s = StripeSettingsService(self._db).get_public_response()
        if (s.stripe_mode or "test") == "live":
            return (s.stripe_live_publishable_key or "").strip()
        return (s.stripe_test_publishable_key or "").strip()

    def create_stripe_subscription_checkout(
        self,
        *,
        user: User,
        plan_name: str,
        billing_interval: str = "month",
    ) -> str:
        """
        Cria sessão Stripe Checkout (assinatura), grava ``billing_checkout_sessions``
        e devolve a URL de redirecionamento.
        """
        base = (getattr(settings, "frontend_origin", None) or "").strip() or "http://localhost:3001"
        success_url = f"{base.rstrip('/')}/dashboard?session_id={{CHECKOUT_SESSION_ID}}"
        cancel_url = f"{base.rstrip('/')}/dashboard/billing"

        try:
            plan_lower = (plan_name or "").strip().lower()
            iv = (billing_interval or "month").strip().lower()
            if iv not in ("month", "year"):
                raise ValueError("billing_interval deve ser month ou year.")
            price = PlanPricingService(self._db).price_brl_for_plan_and_interval(plan_lower, iv)
            bsession = create_billing_checkout_session(
                self._db,
                user_id=user.id,
                plan_name=plan_name,
                assert_total=price,
                checkout_channel="stripe_checkout",
                billing_interval=iv,
            )
            url, cs_id = create_checkout_session(
                user_id=str(user.id),
                plan_name=plan_name,
                success_url=success_url,
                cancel_url=cancel_url,
                db=self._db,
                billing_checkout_session_id=str(bsession.id),
                billing_interval=iv,
            )
            b2 = self._db.get(BillingCheckoutSession, bsession.id)
            if b2 is not None:
                b2.stripe_checkout_session_id = cs_id
                self._db.add(b2)
            self._db.commit()
            return url
        except ValueError as e:
            self._db.rollback()
            raise ValidationError(str(e)) from e
        except Exception:
            self._db.rollback()
            raise

    def create_mercado_pago_pix_plan_payment(
        self,
        *,
        user: User,
        body: MercadoPagoPixPlanPaymentCreate,
    ) -> MercadoPagoPixPlanPaymentResponse:
        """
        Cria cobrança PIX no Mercado Pago e associa a uma sessão de billing local.
        """
        cfg = PaymentRoutingService(self._db).get_public_config()
        if not cfg.pix.enabled or cfg.pix.provider != "mercado_pago":
            raise ValidationError(
                "O PIX não está configurado para Mercado Pago no painel (Encaminhamento)."
            )

        creds = MercadoPagoSettingsService(self._db).get_active_credentials()
        if not creds or not creds.get("access_token"):
            raise ServiceUnavailableError(
                "Mercado Pago não está configurado: falta access token (credencial de produção ou teste)."
            )

        try:
            session = create_billing_checkout_session(
                self._db,
                user_id=user.id,
                plan_name=body.plan_name,
                assert_total=body.transaction_amount,
                checkout_channel="pix",
                billing_interval=body.billing_interval,
            )
            ext_ref = str(session.id)
        except ValueError as e:
            raise ValidationError(str(e)) from e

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
            self._db.rollback()
            logger.warning(
                "PIX Mercado Pago rede: %s",
                e.cause_exc if e.cause_exc is not None else e,
            )
            raise ServiceUnavailableError(str(e)) from e
        except httpx.RequestError as e:
            self._db.rollback()
            logger.warning("PIX Mercado Pago rede (RequestError): %s", e)
            raise ServiceUnavailableError(str(MercadoPagoTransportError(cause=e))) from e
        except ValueError as e:
            self._db.rollback()
            msg = str(e)
            logger.warning("PIX Mercado Pago recusado: %s", msg[:800])
            raise ValidationError(friendly_mercado_pago_error(msg)) from e

        s2 = self._db.get(BillingCheckoutSession, session.id)
        if s2 is not None:
            s2.mercado_pago_payment_id = str(int(raw["payment_id"]))
            self._db.add(s2)
        self._db.commit()

        return MercadoPagoPixPlanPaymentResponse(
            payment_id=raw["payment_id"],
            status=raw["status"],
            qr_code=raw["qr_code"],
            qr_code_base64=raw["qr_code_base64"],
            checkout_session_id=session.id,
        )

    def create_mercado_pago_card_plan_payment(
        self,
        *,
        user: User,
        body: MercadoPagoCardPlanPaymentCreate,
    ) -> MercadoPagoCardPlanPaymentResponse:
        """Cartão via Mercado Pago (Brick); sessão local + chamada ao gateway."""
        cfg = PaymentRoutingService(self._db).get_public_config()
        if not cfg.card.enabled or cfg.card.provider != "mercado_pago":
            raise ValidationError(
                "O cartão não está configurado para Mercado Pago no painel (Encaminhamento)."
            )

        creds = MercadoPagoSettingsService(self._db).get_active_credentials()
        if not creds or not creds.get("access_token"):
            raise ServiceUnavailableError(
                "Mercado Pago não está configurado: falta access token."
            )

        try:
            session = create_billing_checkout_session(
                self._db,
                user_id=user.id,
                plan_name=body.plan_name,
                assert_total=body.transaction_amount,
                checkout_channel="mercado_pago_card",
                billing_interval=body.billing_interval,
            )
            ext_ref = str(session.id)
        except ValueError as e:
            raise ValidationError(str(e)) from e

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
            self._db.rollback()
            logger.warning(
                "Cartão Mercado Pago rede: %s",
                e.cause_exc if e.cause_exc is not None else e,
            )
            raise ServiceUnavailableError(str(e)) from e
        except httpx.RequestError as e:
            self._db.rollback()
            logger.warning("Cartão Mercado Pago rede (RequestError): %s", e)
            raise ServiceUnavailableError(str(MercadoPagoTransportError(cause=e))) from e
        except ValueError as e:
            self._db.rollback()
            raise ValidationError(friendly_mercado_pago_error(str(e))) from e

        s2 = self._db.get(BillingCheckoutSession, session.id)
        if s2 is not None:
            s2.mercado_pago_payment_id = str(raw["payment_id"])
            self._db.add(s2)
        self._db.commit()

        return MercadoPagoCardPlanPaymentResponse(
            payment_id=int(raw["payment_id"]),
            status=str(raw["status"]),
            checkout_session_id=session.id,
        )

    def create_stripe_payment_intent_for_plan(
        self,
        *,
        user: User,
        body: StripePaymentIntentPlanCreate,
    ) -> StripePaymentIntentPlanResponse:
        """Stripe PaymentIntent (Elements); não confundir com Checkout Session de assinatura."""
        cfg = PaymentRoutingService(self._db).get_public_config()
        if not cfg.card.enabled or cfg.card.provider != "stripe":
            raise ValidationError(
                "O cartão não está configurado para Stripe no painel (Encaminhamento)."
            )

        pk = self._stripe_publishable_key()
        if not pk:
            raise ServiceUnavailableError("Stripe: falta chave publicável no modo ativo.")

        creds = StripeSettingsService(self._db).get_active_credentials()
        if not creds or not creds.get("secret_key"):
            raise ServiceUnavailableError("Stripe: falta secret key no modo ativo.")

        try:
            session = create_billing_checkout_session(
                self._db,
                user_id=user.id,
                plan_name=body.plan_name,
                assert_total=body.transaction_amount,
                checkout_channel="stripe_payment_intent",
                billing_interval=body.billing_interval,
            )
        except ValueError as e:
            raise ValidationError(str(e)) from e

        meta = {
            "billing_checkout_session_id": str(session.id),
            "user_id": str(user.id),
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
            self._db.rollback()
            raise ValidationError(str(e)) from e

        s2 = self._db.get(BillingCheckoutSession, session.id)
        if s2 is not None and pi.get("payment_intent_id"):
            s2.stripe_payment_intent_id = str(pi["payment_intent_id"])
            self._db.add(s2)
        self._db.commit()

        return StripePaymentIntentPlanResponse(
            client_secret=pi["client_secret"],
            payment_intent_id=pi["payment_intent_id"],
            publishable_key=pk,
            checkout_session_id=session.id,
        )
