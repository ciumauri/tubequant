"""Testes dos endpoints de billing (Stripe checkout e webhook)."""
from __future__ import annotations

from unittest.mock import patch, MagicMock
from uuid import uuid4

import pytest
from fastapi import status

from app.core.auth import get_password_hash
from app.models.user import User, UserRole


# ---------------------------------------------------------------------------
# Create Checkout Session
# ---------------------------------------------------------------------------

def test_create_checkout_session_sem_auth(client):
    """POST /api/billing/create-checkout-session sem token retorna 401."""
    response = client.post(
        "/api/billing/create-checkout-session",
        json={"plan_name": "creator"},
    )
    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_payment_config_sem_auth(client):
    """GET /api/billing/payment-config é público e devolve pix/card/stripe/mercado_pago."""
    response = client.get("/api/billing/payment-config")
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert "pix" in data and "card" in data
    assert "stripe" in data and "mercado_pago" in data
    assert "plan_prices_brl" in data
    pp = data["plan_prices_brl"]
    assert pp.get("starter") and pp.get("creator") and pp.get("pro")
    assert data["pix"].get("enabled") is True


@patch("app.services.stripe_service._get_stripe_key")
@patch("app.services.stripe_service.stripe.checkout.Session.create")
def test_create_checkout_session_retorna_url(
    mock_session_create,
    mock_get_key,
    client,
    auth_headers,
):
    """Com auth e plano válido, retorna URL do checkout."""
    mock_get_key.return_value = "sk_test_fake"
    mock_session_create.return_value = MagicMock(url="https://checkout.stripe.com/c/pay/cs_test_123")

    response = client.post(
        "/api/billing/create-checkout-session",
        headers=auth_headers,
        json={"plan_name": "creator"},
    )
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert "url" in data
    assert data["url"] == "https://checkout.stripe.com/c/pay/cs_test_123"
    mock_session_create.assert_called_once()
    call_kw = mock_session_create.call_args.kwargs
    assert call_kw["mode"] == "subscription"
    assert call_kw["metadata"]["plan_name"] == "creator"
    assert "user_id" in call_kw["metadata"]
    assert "success_url" in call_kw and "CHECKOUT_SESSION_ID" in call_kw["success_url"]
    assert "cancel_url" in call_kw and "billing" in call_kw["cancel_url"]
    li = call_kw["line_items"][0]["price_data"]
    assert li["recurring"]["interval"] == "month"
    assert call_kw["metadata"].get("billing_interval") == "month"


@patch("app.services.stripe_service._get_stripe_key")
@patch("app.services.stripe_service.stripe.checkout.Session.create")
def test_create_checkout_session_anual_cobranca_anual(
    mock_session_create,
    mock_get_key,
    client,
    auth_headers,
):
    """billing_interval year → Stripe subscription com interval year e metadata."""
    mock_get_key.return_value = "sk_test_fake"
    mock_session_create.return_value = MagicMock(url="https://checkout.stripe.com/c/pay/cs_year")

    response = client.post(
        "/api/billing/create-checkout-session",
        headers=auth_headers,
        json={"plan_name": "creator", "billing_interval": "year"},
    )
    assert response.status_code == status.HTTP_200_OK
    assert response.json()["url"] == "https://checkout.stripe.com/c/pay/cs_year"
    call_kw = mock_session_create.call_args.kwargs
    li = call_kw["line_items"][0]["price_data"]
    assert li["recurring"]["interval"] == "year"
    assert call_kw["metadata"].get("billing_interval") == "year"


@patch("app.services.stripe_service._get_stripe_key")
def test_create_checkout_session_plano_invalido_400(mock_get_key, client, auth_headers):
    """Plano inválido retorna 400."""
    mock_get_key.return_value = "sk_test_fake"

    response = client.post(
        "/api/billing/create-checkout-session",
        headers=auth_headers,
        json={"plan_name": "invalid_plan"},
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "Plano inválido" in response.json().get("detail", "")


@patch("app.services.stripe_service._get_stripe_key")
def test_create_checkout_session_sem_stripe_key_400(mock_get_key, client, auth_headers):
    """Sem STRIPE_SECRET_KEY o serviço levanta ValueError e a API retorna 400."""
    mock_get_key.return_value = None

    response = client.post(
        "/api/billing/create-checkout-session",
        headers=auth_headers,
        json={"plan_name": "creator"},
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.parametrize("plan_name", ["starter", "creator", "pro"])
@patch("app.services.stripe_service._get_stripe_key")
@patch("app.services.stripe_service.stripe.checkout.Session.create")
def test_create_checkout_session_aceita_todos_os_planos(
    mock_session_create,
    mock_get_key,
    plan_name,
    client,
    auth_headers,
):
    """Aceita starter, creator e pro."""
    mock_get_key.return_value = "sk_test_fake"
    mock_session_create.return_value = MagicMock(url="https://checkout.stripe.com/ok")

    response = client.post(
        "/api/billing/create-checkout-session",
        headers=auth_headers,
        json={"plan_name": plan_name},
    )
    assert response.status_code == status.HTTP_200_OK
    assert mock_session_create.call_args.kwargs["metadata"]["plan_name"] == plan_name


# ---------------------------------------------------------------------------
# GET /me — assinatura e histórico
# ---------------------------------------------------------------------------


def test_billing_me_sem_auth_401(client):
    """GET /api/billing/me sem JWT retorna 401."""
    response = client.get("/api/billing/me")
    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_billing_me_com_auth(client, auth_headers):
    """Com auth devolve subscription (plano, slots) e lista payments (pode estar vazia)."""
    response = client.get("/api/billing/me", headers=auth_headers)
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert "subscription" in data
    assert "payments" in data
    sub = data["subscription"]
    assert "plan" in sub
    assert "launch_slots_max" in sub
    assert sub["plan"] in ("starter", "creator", "pro", "enterprise")
    assert isinstance(data["payments"], list)


# ---------------------------------------------------------------------------
# Admin GET /billing-payments — ledger unificado
# ---------------------------------------------------------------------------


def test_admin_billing_payments_sem_auth_401(client):
    response = client.get("/api/admin/billing-payments")
    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_admin_billing_payments_user_nao_admin_403(client, auth_headers):
    """Utilizador normal não acede ao ledger."""
    response = client.get("/api/admin/billing-payments", headers=auth_headers)
    assert response.status_code == status.HTTP_403_FORBIDDEN


def test_admin_billing_payments_admin_ok(client, auth_headers_admin):
    """Admin recebe lista paginada (pode estar vazia)."""
    response = client.get("/api/admin/billing-payments", headers=auth_headers_admin)
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert "items" in data and "total" in data
    assert "skip" in data and "limit" in data
    assert isinstance(data["items"], list)


# ---------------------------------------------------------------------------
# Webhook
# ---------------------------------------------------------------------------

@patch("app.api.billing.settings")
def test_webhook_sem_secret_retorna_200_ignorando(mock_settings, client):
    """Se STRIPE_WEBHOOK_SECRET não está configurado, retorna 200 e não processa."""
    mock_settings.stripe_webhook_secret = ""

    response = client.post(
        "/api/billing/webhook",
        content=b'{"type":"checkout.session.completed"}',
        headers={"stripe-signature": "v0,xxx"},
    )
    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {"received": True}


@patch("app.api.billing.settings")
def test_webhook_assinatura_invalida_400(mock_settings, client):
    """Payload ou assinatura inválidos retornam 400."""
    mock_settings.stripe_webhook_secret = "whsec_test"

    with patch("stripe.Webhook.construct_event") as mock_construct:
        mock_construct.side_effect = ValueError("Invalid payload")

        response = client.post(
            "/api/billing/webhook",
            content=b'{"type":"checkout.session.completed"}',
            headers={"stripe-signature": "v0,bad"},
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST


@patch("app.api.billing.settings")
def test_webhook_evento_outro_tipo_200(mock_settings, client):
    """Evento que não é checkout.session.completed retorna 200 sem atualizar user."""
    mock_settings.stripe_webhook_secret = "whsec_test"

    mock_event = MagicMock()
    mock_event.type = "customer.subscription.updated"
    mock_event.data.object = {}

    with patch("stripe.Webhook.construct_event", return_value=mock_event):
        response = client.post(
            "/api/billing/webhook",
            content=b'{"type":"customer.subscription.updated"}',
            headers={"stripe-signature": "v0,sig"},
        )
        assert response.status_code == status.HTTP_200_OK
        assert response.json() == {"received": True}


@patch("app.api.billing.settings")
def test_webhook_checkout_completed_atualiza_plan(mock_settings, client, db_session):
    """checkout.session.completed com metadata válido atualiza subscription_plan do user."""
    mock_settings.stripe_webhook_secret = "whsec_test"

    user = User(
        email="webhook_user@example.com",
        password_hash=get_password_hash("x"),
        role=UserRole.USER,
        subscription_plan="starter",
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    user_id_str = str(user.id)

    mock_event = MagicMock()
    mock_event.type = "checkout.session.completed"
    mock_event.data.object = {
        "metadata": {"user_id": user_id_str, "plan_name": "creator"},
        "client_reference_id": user_id_str,
    }

    with patch("stripe.Webhook.construct_event", return_value=mock_event):
        response = client.post(
            "/api/billing/webhook",
            content=b'{"type":"checkout.session.completed"}',
            headers={"stripe-signature": "v0,sig"},
        )
        assert response.status_code == status.HTTP_200_OK

    db_session.expire_all()
    from app.models.user import User as UserModel
    updated = db_session.query(UserModel).filter(UserModel.id == user.id).first()
    assert updated is not None
    assert updated.subscription_plan == "creator"


def test_mercado_pago_pix_schema_aceita_valor_com_virgula():
    """transaction_amount como string com vírgula decimal (422 em clientes BR)."""
    from decimal import Decimal

    from app.schemas.billing_checkout import MercadoPagoPixPlanPaymentCreate

    m = MercadoPagoPixPlanPaymentCreate(
        plan_name="creator",
        transaction_amount="97,00",
        payer_email="a@b.com",
        payer_full_name="João Silva",
        payer_tax_id="52998224725",
    )
    assert m.transaction_amount == Decimal("97.00")
