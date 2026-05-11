import {
  DEFAULT_PLAN_PRICES_BRL,
  createCheckoutSession,
  createMercadoPagoPixPlanPayment,
  formatBillingApiDetail,
  formatPlanPriceBrl,
  getBillingMe,
  getBillingPaymentConfig,
  pollBillingCheckoutSession,
  type PlanName,
} from '@/lib/api/billing';

jest.mock('@/lib/api/config', () => ({
  getApiBaseUrl: () => 'http://localhost:8000',
  getAuthHeaders: () => ({ Authorization: 'Bearer x' }),
}));

describe('billing', () => {
  beforeEach(() => {
    (global.fetch as jest.Mock).mockReset();
  });

  describe('formatBillingApiDetail', () => {
    it('null ou vazio → fallback', () => {
      expect(formatBillingApiDetail(null)).toBe('Erro na API');
      expect(formatBillingApiDetail('', 'fb')).toBe('fb');
    });

    it('string → devolve a string', () => {
      expect(formatBillingApiDetail('msg')).toBe('msg');
    });

    it('array Pydantic com loc e msg', () => {
      const detail = [
        { loc: ['body', 'field'], msg: 'obrigatório' },
        { loc: ['query', 0], msg: 'inválido' },
      ];
      expect(formatBillingApiDetail(detail)).toContain('body → field');
      expect(formatBillingApiDetail(detail)).toContain('obrigatório');
    });

    it('array com item não-objeto', () => {
      expect(formatBillingApiDetail([1, 'x'])).toContain('1');
    });

    it('outros tipos → fallback', () => {
      expect(formatBillingApiDetail({ a: 1 })).toBe('Erro na API');
    });
  });

  describe('formatPlanPriceBrl', () => {
    it('formata número válido', () => {
      expect(formatPlanPriceBrl('47.00')).toMatch(/R\$\s*47/);
    });

    it('NaN devolve valor cru', () => {
      expect(formatPlanPriceBrl('n/a')).toBe('R$ n/a');
    });
  });

  it('DEFAULT_PLAN_PRICES_BRL tem os três planos', () => {
    expect(DEFAULT_PLAN_PRICES_BRL.starter).toBeTruthy();
    expect(DEFAULT_PLAN_PRICES_BRL.creator).toBeTruthy();
    expect(DEFAULT_PLAN_PRICES_BRL.pro).toBeTruthy();
  });

  it('getBillingPaymentConfig GET público', async () => {
    const dto = {
      pix: { enabled: true, provider: 'mercado_pago' as const, display_name: 'PIX' },
      card: { enabled: true, provider: 'stripe' as const, display_name: 'Cartão' },
      stripe: { publishable_key: 'pk' },
      mercado_pago: { public_key: 'mp' },
      plan_prices_brl: { starter: '1', creator: '2', pro: '3' },
    };
    (global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: async () => dto });
    await expect(getBillingPaymentConfig()).resolves.toEqual(dto);
    expect(global.fetch).toHaveBeenCalledWith('http://localhost:8000/api/billing/payment-config');
  });

  it('getBillingPaymentConfig lança se !ok', async () => {
    (global.fetch as jest.Mock).mockResolvedValueOnce({ ok: false });
    await expect(getBillingPaymentConfig()).rejects.toThrow(/configuração de pagamento/);
  });

  it('createCheckoutSession POST', async () => {
    (global.fetch as jest.Mock).mockResolvedValueOnce({
      ok: true,
      json: async () => ({ url: 'https://checkout' }),
    });
    const r = await createCheckoutSession('pro' as PlanName, 'year');
    expect(r.url).toBe('https://checkout');
    const [, init] = (global.fetch as jest.Mock).mock.calls[0];
    expect(init.method).toBe('POST');
    expect(JSON.parse(init.body)).toEqual({ plan_name: 'pro', billing_interval: 'year' });
  });

  it('createCheckoutSession usa detail do JSON em erro', async () => {
    (global.fetch as jest.Mock).mockResolvedValueOnce({
      ok: false,
      statusText: 'Bad',
      json: async () => ({ detail: 'Plano inválido' }),
    });
    await expect(createCheckoutSession('starter')).rejects.toThrow('Plano inválido');
  });

  it('createMercadoPagoPixPlanPayment usa formatBillingApiDetail', async () => {
    (global.fetch as jest.Mock).mockResolvedValueOnce({
      ok: false,
      json: async () => ({ detail: [{ loc: ['body'], msg: 'erro' }] }),
    });
    await expect(
      createMercadoPagoPixPlanPayment({
        plan_name: 'creator',
        transaction_amount: '10',
        payer_email: 'a@b.com',
        payer_full_name: 'A',
        payer_tax_id: '000',
      })
    ).rejects.toThrow(/body/);
  });

  it('createMercadoPagoPixPlanPayment sucesso', async () => {
    const res = {
      payment_id: 1,
      status: 'pending',
      qr_code: 'x',
      qr_code_base64: 'y',
      checkout_session_id: 's',
    };
    (global.fetch as jest.Mock).mockResolvedValueOnce({ ok: true, json: async () => res });
    await expect(
      createMercadoPagoPixPlanPayment({
        plan_name: 'starter',
        transaction_amount: '47',
        payer_email: 'a@b.com',
        payer_full_name: 'A',
        payer_tax_id: '000',
      })
    ).resolves.toEqual(res);
  });

  it('pollBillingCheckoutSession', async () => {
    (global.fetch as jest.Mock).mockResolvedValueOnce({
      ok: true,
      json: async () => ({ status: 'complete', subscription_plan: 'pro' }),
    });
    await expect(pollBillingCheckoutSession('sess')).resolves.toMatchObject({ status: 'complete' });
  });

  it('pollBillingCheckoutSession erro sem detail string', async () => {
    (global.fetch as jest.Mock).mockResolvedValueOnce({
      ok: false,
      json: async () => ({ detail: { x: 1 } }),
    });
    await expect(pollBillingCheckoutSession('sess')).rejects.toThrow(/consultar sessão/);
  });

  it('getBillingMe aplica limite 1–200', async () => {
    (global.fetch as jest.Mock).mockResolvedValueOnce({
      ok: true,
      json: async () => ({ subscription: { plan: 'pro', trial_ends_at: null, trial_active: false, launch_slots_max: 3 }, payments: [] }),
    });
    await getBillingMe(999);
    expect((global.fetch as jest.Mock).mock.calls[0][0]).toContain('limit=200');
    (global.fetch as jest.Mock).mockResolvedValueOnce({
      ok: true,
      json: async () => ({ subscription: { plan: 'pro', trial_ends_at: null, trial_active: false, launch_slots_max: 3 }, payments: [] }),
    });
    await getBillingMe(0);
    expect((global.fetch as jest.Mock).mock.calls[1][0]).toContain('limit=1');
  });

  it('getBillingMe erro com detail', async () => {
    (global.fetch as jest.Mock).mockResolvedValueOnce({
      ok: false,
      json: async () => ({ detail: 'sem acesso' }),
    });
    await expect(getBillingMe()).rejects.toThrow('sem acesso');
  });
});
