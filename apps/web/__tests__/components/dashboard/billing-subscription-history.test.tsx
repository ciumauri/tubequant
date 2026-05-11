import React from 'react';
import { render, screen } from '@testing-library/react';
import '@testing-library/jest-dom';
import { BillingSubscriptionHistory } from '@/components/dashboard/billing-subscription-history';
import type { BillingMeDto } from '@/lib/api/billing';

const baseSubscription: BillingMeDto['subscription'] = {
  plan: 'creator',
  trial_ends_at: null,
  trial_active: false,
  launch_slots_max: 3,
};

describe('BillingSubscriptionHistory', () => {
  it('mostra loader quando loading', () => {
    const { container } = render(<BillingSubscriptionHistory billingMe={null} loading />);
    expect(container.querySelector('.animate-spin')).toBeInTheDocument();
  });

  it('mostra erro quando billingMe é null e não está a carregar', () => {
    render(<BillingSubscriptionHistory billingMe={null} loading={false} />);
    expect(screen.getByText(/Não foi possível carregar a assinatura/)).toBeInTheDocument();
  });

  it('modo full mostra resumo e tabela de pagamentos', () => {
    const billingMe: BillingMeDto = {
      subscription: { ...baseSubscription, trial_active: true, trial_ends_at: '2030-01-15T12:00:00.000Z' },
      payments: [
        {
          id: 'p1',
          plan_name: 'pro',
          amount_brl: '197.00',
          status: 'fulfilled',
          checkout_channel: 'stripe',
          channel_label: 'Cartão',
          mercado_pago_payment_id: null,
          stripe_payment_intent_id: 'pi_x',
          stripe_checkout_session_id: 'cs_x',
          created_at: '2030-01-10T10:00:00.000Z',
          updated_at: null,
        },
        {
          id: 'p2',
          plan_name: 'creator',
          amount_brl: '97,00',
          status: 'pending',
          checkout_channel: 'pix',
          channel_label: 'PIX',
          mercado_pago_payment_id: '1',
          stripe_payment_intent_id: null,
          stripe_checkout_session_id: null,
          created_at: '2030-01-09T10:00:00.000Z',
          updated_at: null,
        },
      ],
    };
    render(<BillingSubscriptionHistory billingMe={billingMe} loading={false} mode="full" />);
    expect(screen.getByText(/Plano atual/)).toBeInTheDocument();
    expect(screen.getAllByText('creator').length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText(/Trial ativo até/)).toBeInTheDocument();
    expect(screen.getByText(/Pago/)).toBeInTheDocument();
    expect(screen.getByText(/Pendente/)).toBeInTheDocument();
    expect(screen.getByText('PIX')).toBeInTheDocument();
  });

  it('modo payments-only omite resumo', () => {
    const billingMe: BillingMeDto = {
      subscription: baseSubscription,
      payments: [],
    };
    render(<BillingSubscriptionHistory billingMe={billingMe} loading={false} mode="payments-only" />);
    expect(screen.queryByText(/Plano atual/)).not.toBeInTheDocument();
    expect(screen.getByText(/Ainda não há tentativas de pagamento/)).toBeInTheDocument();
  });

  it('estado de pagamento desconhecido mostra o código cru', () => {
    const billingMe: BillingMeDto = {
      subscription: baseSubscription,
      payments: [
        {
          id: 'p3',
          plan_name: 'starter',
          amount_brl: '10',
          status: 'refunded',
          checkout_channel: null,
          channel_label: '—',
          mercado_pago_payment_id: null,
          stripe_payment_intent_id: null,
          stripe_checkout_session_id: null,
          created_at: '2030-01-01T00:00:00.000Z',
          updated_at: null,
        },
      ],
    };
    render(<BillingSubscriptionHistory billingMe={billingMe} loading={false} />);
    expect(screen.getByText('refunded')).toBeInTheDocument();
  });
});
