# 💳 IMPLEMENTAÇÃO: STRIPE SDK (CHECKOUT & WEBHOOKS)

## 1. INSTALAÇÃO DO SDK

- Instalar `stripe` (npm ou pip). No backend Python: `stripe>=8.0.0` em `requirements.txt`.
- Configurar no `.env` da API:
  - `STRIPE_SECRET_KEY` — chave secreta do Stripe (Dashboard → Developers → API keys).
  - `STRIPE_WEBHOOK_SECRET` — assinatura do webhook (Dashboard → Developers → Webhooks → adicionar endpoint).
  - `FRONTEND_ORIGIN` — origem do front (ex.: `http://localhost:3001` ou `https://app.tubequant.com`) para montar Success URL e Cancel URL do checkout.
- **Webhook URL** a configurar no Stripe: `https://sua-api.com/api/billing/webhook` (método POST).

## 2. ROTA: CREATE CHECKOUT SESSION

O sistema deve criar uma sessão do Stripe vinculando o `user_id` para saber quem pagou.

- **Metadata:** Enviar `user_id` e `plan_name` (starter, creator, pro).
- **Success URL:** `/dashboard?session_id={CHECKOUT_SESSION_ID}`
- **Cancel URL:** `/dashboard/billing`

## 3. ROTA: WEBHOOK HANDLER (O CÉREBRO)

O Webhook deve processar o evento `checkout.session.completed`:

1. Validar a assinatura do Stripe (Segurança).
2. Extrair o `user_id` do metadata.
3. Atualizar a tabela `users` → `subscription_plan = metadata.plan_name`.
4. (Opcional) Enviar e-mail de boas-vindas: *"Seu slot de faturamento em dólar foi liberado!"*.

---

## 4. PROMPT PARA O CURSOR

> "Cursor, vamos implementar o Stripe usando o SDK oficial:
>
> 1. **Checkout Service:** Crie um serviço que use o `stripe.checkout.sessions.create`.
>    - Configure os planos: Starter, Creator e Pro.
>    - Use `subscription` como modo de pagamento.
>    - Passe o ID do usuário logado no `client_reference_id`.
> 2. **Webhook Endpoint:** Crie a rota de webhook para escutar `checkout.session.completed`.
>    - Quando o pagamento for confirmado, atualize o `subscription_plan` do usuário no banco de dados.
> 3. **UI de Billing:** Na página de planos, cada botão deve disparar a criação da sessão de checkout para o plano correspondente.
> 4. **Segurança:** Certifique-se de usar `stripe.webhooks.constructEvent` para validar que a requisição veio realmente do Stripe."

---

## 5. ESTRATÉGIA DE PREÇOS (ANCORAGEM)

Para o usuário que quer faturar em dólar, usar **ancoragem** nos cards de preço:

| Plano   | Preço Sugerido (R$) | Copy (O "Pulo do Gato") |
|--------|----------------------|--------------------------|
| Starter | R$ 47 / mês         | "Valide seu primeiro canal. Ideal para iniciantes." |
| **Creator** | **R$ 97 / mês** | **"O MAIS VENDIDO: 3 Canais. 1 p/ Brasil + 2 p/ Gringa. Triplique seu faturamento."** |
| Pro    | R$ 197 / mês        | "Escala Máxima. 10 Canais. Suporte para faturar alto em dólar." |

**Dica:** O plano Creator deve ser o que mais brilha na tela. É o meio termo perfeito: não é tão limitado quanto o Starter, nem tão caro quanto o Pro.
