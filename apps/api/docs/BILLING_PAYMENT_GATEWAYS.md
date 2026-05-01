# Gateways de pagamento (Stripe e Mercado Pago)

Este documento descreve a configuração em base de dados, as rotas públicas de billing e os webhooks. Complementa variáveis de ambiente como `STRIPE_SECRET_KEY` e `STRIPE_WEBHOOK_SECRET`, que continuam a funcionar como **fallback** quando a linha de configuração na BD não tem credenciais completas.

## Migração

A revisão Alembic `050_billing_payment_gateways` cria:

- `platform_stripe_settings` (id fixo `1`) — modo live/test, chaves publicáveis, segredos cifrados (Fernet), faixas de comissão em JSON.
- `platform_mercado_pago_settings` (id `1`) — modo production/test, chaves e tokens cifrados.
- `platform_payment_routing` (id `1`) — `pix_provider` e `card_provider` (`mercado_pago`, `stripe` ou `none`).
- `billing_checkout_sessions` — sessões para PIX / cartão MP / PaymentIntent Stripe (valor esperado por plano).

Criptografia: `app/core/secret_crypto.py` — usa `ENCRYPTION_KEY` (Fernet válido) quando definida; caso contrário deriva da `SECRET_KEY` (comportamento documentado no módulo).

## Admin (JWT + role ADMIN)

| Método | Caminho | Descrição |
|--------|---------|-------------|
| GET | `/api/admin/stripe-settings` | Lê Stripe (sem expor segredos; apenas flags «configurado»). |
| PATCH | `/api/admin/stripe-settings` | Atualiza modo, publishable keys, segredos (omitir ou string vazia para limpar onde aplicável). |
| GET | `/api/admin/mercado-pago-settings` | Lê Mercado Pago (metadados). |
| PATCH | `/api/admin/mercado-pago-settings` | Atualiza modo e credenciais. |
| GET | `/api/admin/payment-routing` | Lê encaminhamento PIX / cartão. |
| PATCH | `/api/admin/payment-routing` | Atualiza encaminhamento. |

## Billing — utilizador e público

| Método | Caminho | Auth | Descrição |
|--------|---------|------|-----------|
| GET | `/api/billing/payment-config` | Não | Chaves publicáveis e encaminhamento para o front (checkout). |
| POST | `/api/billing/create-checkout-session` | Sim | Stripe Checkout **assinatura** (metadata `user_id`, `plan_name`). |
| POST | `/api/billing/mercadopago/pix-payment` | Sim | PIX MP para plano; cria `BillingCheckoutSession`. Corpo: `plan_name`, `transaction_amount`, `payer_email`, **`payer_full_name`** (nome e sobrenome), **`payer_tax_id`** (CPF ou CNPJ válido, com ou sem máscara). O backend envia `payer.first_name`, `payer.last_name` e `payer.identification` à API do Mercado Pago (requisito de qualidade de integração PIX). |
| POST | `/api/billing/mercadopago/card-payment` | Sim | Cartão MP (token Brick). |
| POST | `/api/billing/stripe/payment-intent` | Sim | PaymentIntent Stripe (Elements) para plano. |
| GET | `/api/billing/sessions/{uuid}/poll` | Sim | Estado da sessão; tenta fulfillment tolerante a atrasos de webhook. |
| POST | `/api/billing/webhook` | Stripe (assinatura) | Evento `checkout.session.completed` → atualiza `users.subscription_plan`. |

Segredo do webhook **Checkout**: primeiro o webhook secret do modo ativo na BD; se vazio, usa `STRIPE_WEBHOOK_SECRET` no ambiente.

## Webhooks adicionais (PaymentIntent / PIX)

Configurar no painel Stripe e Mercado Pago a URL pública da API:

- **Mercado Pago** (notificações e IPN): `POST` e `GET` em `{API_URL}/api/webhooks/mercadopago`.
- **Stripe** (eventos com PaymentIntent, ex. `payment_intent.succeeded`): `{API_URL}/api/webhooks/stripe`.

O segredo usado na verificação HMAC do POST `/api/webhooks/stripe` é o webhook secret das credenciais Stripe ativas na BD, ou `STRIPE_WEBHOOK_SECRET` se não estiver na BD.

## Fluxos resumidos

1. **Assinatura só Stripe (Checkout)** — fluxo original; não exige linhas nas novas tabelas se `STRIPE_SECRET_KEY` e `STRIPE_WEBHOOK_SECRET` estiverem no `.env`.
2. **PIX / cartão alternativo** — o front deve chamar `GET /api/billing/payment-config`, respeitar `pix` / `card` e usar os endpoints POST acima; após pagamento, fazer polling em `/api/billing/sessions/{id}/poll` até `status: fulfilled`.
