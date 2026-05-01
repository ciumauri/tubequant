'use client';

import { useCallback, useEffect, useState } from 'react';
import { Loader2, Wallet, RefreshCw } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Label } from '@/components/ui/label';
import { Input } from '@/components/ui/input';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { toast } from '@/lib/utils/toast';
import {
  getAdminStripeSettings,
  patchAdminStripeSettings,
  getAdminMercadoPagoSettings,
  patchAdminMercadoPagoSettings,
  getAdminPaymentRouting,
  patchAdminPaymentRouting,
  getAdminPlanPrices,
  patchAdminPlanPrices,
  type AdminStripeSettings,
  type AdminMercadoPagoSettings,
  type PaymentRoutingProvider,
  type StripeMode,
  type MercadoPagoMode,
} from '@/lib/api/admin-payment-gateways';

export function AdminPaymentGatewaysPage() {
  const [subTab, setSubTab] = useState<'stripe' | 'mercado_pago'>('stripe');
  const [loading, setLoading] = useState(true);
  const [savingRouting, setSavingRouting] = useState(false);
  const [savingStripe, setSavingStripe] = useState(false);
  const [savingMp, setSavingMp] = useState(false);
  const [savingPlanPrices, setSavingPlanPrices] = useState(false);

  const [routing, setRouting] = useState<{
    pix_provider: PaymentRoutingProvider;
    card_provider: PaymentRoutingProvider;
  }>({ pix_provider: 'mercado_pago', card_provider: 'stripe' });

  const [planPricesForm, setPlanPricesForm] = useState({
    starter_price_brl: '',
    creator_price_brl: '',
    pro_price_brl: '',
  });

  const [stripeMeta, setStripeMeta] = useState<Pick<
    AdminStripeSettings,
    | 'live_secret_configured'
    | 'test_secret_configured'
    | 'live_webhook_secret_configured'
    | 'test_webhook_secret_configured'
  > | null>(null);
  const [stripeForm, setStripeForm] = useState({
    stripe_mode: 'test' as StripeMode,
    stripe_live_publishable_key: '',
    stripe_test_publishable_key: '',
    stripe_live_secret: '',
    stripe_test_secret: '',
    stripe_live_webhook_secret: '',
    stripe_test_webhook_secret: '',
    commission_tiers_json: '[]',
  });

  const [mpMeta, setMpMeta] = useState<Pick<
    AdminMercadoPagoSettings,
    | 'production_access_token_configured'
    | 'test_access_token_configured'
    | 'production_webhook_secret_configured'
    | 'test_webhook_secret_configured'
  > | null>(null);
  const [mpForm, setMpForm] = useState({
    mp_mode: 'test' as MercadoPagoMode,
    production_public_key: '',
    test_public_key: '',
    production_access_token: '',
    test_access_token: '',
    production_webhook_secret: '',
    test_webhook_secret: '',
  });

  const loadRouting = useCallback(async () => {
    const d = await getAdminPaymentRouting();
    setRouting({ pix_provider: d.pix_provider, card_provider: d.card_provider });
  }, []);

  const loadPlanPrices = useCallback(async () => {
    const d = await getAdminPlanPrices();
    setPlanPricesForm({
      starter_price_brl: d.starter_price_brl,
      creator_price_brl: d.creator_price_brl,
      pro_price_brl: d.pro_price_brl,
    });
  }, []);

  const loadStripe = useCallback(async () => {
    const data = await getAdminStripeSettings();
    setStripeMeta({
      live_secret_configured: data.live_secret_configured,
      test_secret_configured: data.test_secret_configured,
      live_webhook_secret_configured: data.live_webhook_secret_configured,
      test_webhook_secret_configured: data.test_webhook_secret_configured,
    });
    setStripeForm((s) => ({
      ...s,
      stripe_mode: (data.stripe_mode === 'live' ? 'live' : 'test') as StripeMode,
      stripe_live_publishable_key: data.stripe_live_publishable_key ?? '',
      stripe_test_publishable_key: data.stripe_test_publishable_key ?? '',
      stripe_live_secret: '',
      stripe_test_secret: '',
      stripe_live_webhook_secret: '',
      stripe_test_webhook_secret: '',
      commission_tiers_json: JSON.stringify(data.commission_tiers ?? [], null, 2),
    }));
  }, []);

  const loadMp = useCallback(async () => {
    const data = await getAdminMercadoPagoSettings();
    setMpMeta({
      production_access_token_configured: data.production_access_token_configured,
      test_access_token_configured: data.test_access_token_configured,
      production_webhook_secret_configured: data.production_webhook_secret_configured,
      test_webhook_secret_configured: data.test_webhook_secret_configured,
    });
    setMpForm((f) => ({
      ...f,
      mp_mode: (data.mp_mode === 'production' ? 'production' : 'test') as MercadoPagoMode,
      production_public_key: data.production_public_key ?? '',
      test_public_key: data.test_public_key ?? '',
      production_access_token: '',
      test_access_token: '',
      production_webhook_secret: '',
      test_webhook_secret: '',
    }));
  }, []);

  const loadAll = useCallback(async () => {
    setLoading(true);
    try {
      await Promise.all([loadRouting(), loadStripe(), loadMp(), loadPlanPrices()]);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : 'Erro ao carregar gateways');
    } finally {
      setLoading(false);
    }
  }, [loadRouting, loadStripe, loadMp, loadPlanPrices]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleSavePlanPrices = async () => {
    setSavingPlanPrices(true);
    try {
      const updated = await patchAdminPlanPrices({
        starter_price_brl: planPricesForm.starter_price_brl.trim(),
        creator_price_brl: planPricesForm.creator_price_brl.trim(),
        pro_price_brl: planPricesForm.pro_price_brl.trim(),
      });
      setPlanPricesForm({
        starter_price_brl: updated.starter_price_brl,
        creator_price_brl: updated.creator_price_brl,
        pro_price_brl: updated.pro_price_brl,
      });
      toast.success('Preços dos planos guardados');
    } catch (e) {
      toast.error(e instanceof Error ? e.message : 'Erro ao guardar preços');
    } finally {
      setSavingPlanPrices(false);
    }
  };

  const handleSaveRouting = async () => {
    setSavingRouting(true);
    try {
      await patchAdminPaymentRouting({
        pix_provider: routing.pix_provider,
        card_provider: routing.card_provider,
      });
      toast.success('Encaminhamento guardado');
      await loadRouting();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : 'Erro ao guardar');
    } finally {
      setSavingRouting(false);
    }
  };

  const handleSaveStripe = async () => {
    let tiers: AdminStripeSettings['commission_tiers'];
    try {
      tiers = JSON.parse(stripeForm.commission_tiers_json) as AdminStripeSettings['commission_tiers'];
      if (!Array.isArray(tiers)) throw new Error('commission_tiers tem de ser um array JSON');
    } catch {
      toast.error('JSON das faixas de comissão inválido');
      return;
    }
    setSavingStripe(true);
    try {
      const body: Parameters<typeof patchAdminStripeSettings>[0] = {
        stripe_mode: stripeForm.stripe_mode,
        stripe_live_publishable_key: stripeForm.stripe_live_publishable_key.trim() || null,
        stripe_test_publishable_key: stripeForm.stripe_test_publishable_key.trim() || null,
        commission_tiers: tiers,
      };
      if (stripeForm.stripe_live_secret.trim()) body.stripe_live_secret = stripeForm.stripe_live_secret.trim();
      if (stripeForm.stripe_test_secret.trim()) body.stripe_test_secret = stripeForm.stripe_test_secret.trim();
      if (stripeForm.stripe_live_webhook_secret.trim())
        body.stripe_live_webhook_secret = stripeForm.stripe_live_webhook_secret.trim();
      if (stripeForm.stripe_test_webhook_secret.trim())
        body.stripe_test_webhook_secret = stripeForm.stripe_test_webhook_secret.trim();
      await patchAdminStripeSettings(body);
      toast.success('Stripe guardado');
      await loadStripe();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : 'Erro ao guardar Stripe');
    } finally {
      setSavingStripe(false);
    }
  };

  const handleSaveMp = async () => {
    setSavingMp(true);
    try {
      const body: Parameters<typeof patchAdminMercadoPagoSettings>[0] = {
        mp_mode: mpForm.mp_mode,
        production_public_key: mpForm.production_public_key.trim() || null,
        test_public_key: mpForm.test_public_key.trim() || null,
      };
      if (mpForm.production_access_token.trim())
        body.production_access_token = mpForm.production_access_token.trim();
      if (mpForm.test_access_token.trim()) body.test_access_token = mpForm.test_access_token.trim();
      if (mpForm.production_webhook_secret.trim())
        body.production_webhook_secret = mpForm.production_webhook_secret.trim();
      if (mpForm.test_webhook_secret.trim()) body.test_webhook_secret = mpForm.test_webhook_secret.trim();
      await patchAdminMercadoPagoSettings(body);
      toast.success('Mercado Pago guardado');
      await loadMp();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : 'Erro ao guardar Mercado Pago');
    } finally {
      setSavingMp(false);
    }
  };

  if (loading) {
    return (
      <div className="flex min-h-[40vh] items-center justify-center">
        <Loader2 className="size-8 animate-spin text-muted-foreground" />
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-4xl space-y-8 p-4 pb-16 md:p-6">
      <div className="flex items-start gap-3">
        <div className="rounded-lg bg-brand/10 p-2 text-brand">
          <Wallet className="size-6" />
        </div>
        <div>
          <h1 className="text-xl font-semibold tracking-tight md:text-2xl">Gateways de pagamento</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Stripe e Mercado Pago na base de dados (segredos cifrados). Encaminhamento PIX / cartão e preços mensais entram no checkout público em{' '}
            <code className="rounded bg-muted px-1 text-xs">/api/billing/payment-config</code>.
          </p>
        </div>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Encaminhamento</CardTitle>
          <CardDescription>
            Defina qual gateway trata o PIX e qual trata o cartão. Configure as chaves nas abas abaixo.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-4 sm:flex-row sm:flex-wrap sm:items-end">
          <div className="space-y-2 sm:min-w-[200px]">
            <Label>PIX</Label>
            <Select
              value={routing.pix_provider}
              onValueChange={(v) => setRouting((r) => ({ ...r, pix_provider: v as PaymentRoutingProvider }))}
            >
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="mercado_pago">Mercado Pago</SelectItem>
                <SelectItem value="stripe">Stripe</SelectItem>
                <SelectItem value="none">Nenhum</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <div className="space-y-2 sm:min-w-[200px]">
            <Label>Cartão</Label>
            <Select
              value={routing.card_provider}
              onValueChange={(v) => setRouting((r) => ({ ...r, card_provider: v as PaymentRoutingProvider }))}
            >
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="stripe">Stripe</SelectItem>
                <SelectItem value="mercado_pago">Mercado Pago</SelectItem>
                <SelectItem value="none">Nenhum</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <div className="flex gap-2">
            <Button type="button" onClick={() => void handleSaveRouting()} disabled={savingRouting}>
              {savingRouting ? <Loader2 className="mr-2 size-4 animate-spin" /> : null}
              Guardar encaminhamento
            </Button>
            <Button type="button" variant="outline" size="icon" onClick={() => void loadRouting()} title="Recarregar">
              <RefreshCw className="size-4" />
            </Button>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Preços dos planos (BRL / mês)</CardTitle>
          <CardDescription>
            Starter, Creator e Pro usados no Stripe Checkout, PIX Mercado Pago e PaymentIntent. Use ponto ou vírgula (ex.: 97 ou 97,50).
          </CardDescription>
        </CardHeader>
        <CardContent className="grid gap-4 sm:grid-cols-3">
          <div className="space-y-2">
            <Label>Starter</Label>
            <Input
              inputMode="decimal"
              value={planPricesForm.starter_price_brl}
              onChange={(e) => setPlanPricesForm((p) => ({ ...p, starter_price_brl: e.target.value }))}
              placeholder="47.00"
              autoComplete="off"
            />
          </div>
          <div className="space-y-2">
            <Label>Creator</Label>
            <Input
              inputMode="decimal"
              value={planPricesForm.creator_price_brl}
              onChange={(e) => setPlanPricesForm((p) => ({ ...p, creator_price_brl: e.target.value }))}
              placeholder="97.00"
              autoComplete="off"
            />
          </div>
          <div className="space-y-2">
            <Label>Pro</Label>
            <Input
              inputMode="decimal"
              value={planPricesForm.pro_price_brl}
              onChange={(e) => setPlanPricesForm((p) => ({ ...p, pro_price_brl: e.target.value }))}
              placeholder="197.00"
              autoComplete="off"
            />
          </div>
          <div className="flex flex-wrap gap-2 sm:col-span-3">
            <Button type="button" onClick={() => void handleSavePlanPrices()} disabled={savingPlanPrices}>
              {savingPlanPrices ? <Loader2 className="mr-2 size-4 animate-spin" /> : null}
              Guardar preços
            </Button>
            <Button type="button" variant="outline" size="icon" onClick={() => void loadPlanPrices()} title="Recarregar">
              <RefreshCw className="size-4" />
            </Button>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">URLs de webhook (referência)</CardTitle>
          <CardDescription className="space-y-1 font-mono text-xs">
            <div>Checkout assinatura: POST …/api/billing/webhook</div>
            <div>PaymentIntent / PIX (notificações): POST …/api/webhooks/stripe e …/api/webhooks/mercadopago</div>
          </CardDescription>
        </CardHeader>
      </Card>

      <Tabs value={subTab} onValueChange={(v) => setSubTab(v as 'stripe' | 'mercado_pago')}>
        <TabsList className="grid w-full max-w-md grid-cols-2">
          <TabsTrigger value="stripe">Stripe</TabsTrigger>
          <TabsTrigger value="mercado_pago">Mercado Pago</TabsTrigger>
        </TabsList>

        <TabsContent value="stripe" className="mt-6 space-y-6">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Stripe</CardTitle>
              <CardDescription>Modo ativo, chaves publicáveis e segredos (nunca reapresentados após guardar).</CardDescription>
            </CardHeader>
            <CardContent className="space-y-6">
              <div className="flex flex-wrap gap-2">
                <Button
                  type="button"
                  size="sm"
                  variant={stripeForm.stripe_mode === 'live' ? 'default' : 'outline'}
                  onClick={() => setStripeForm((s) => ({ ...s, stripe_mode: 'live' }))}
                >
                  Live
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant={stripeForm.stripe_mode === 'test' ? 'default' : 'outline'}
                  onClick={() => setStripeForm((s) => ({ ...s, stripe_mode: 'test' }))}
                >
                  Test
                </Button>
              </div>

              <div className="grid gap-4 md:grid-cols-2">
                <div className="space-y-2">
                  <Label>Publishable key (live)</Label>
                  <Input
                    value={stripeForm.stripe_live_publishable_key}
                    onChange={(e) => setStripeForm((s) => ({ ...s, stripe_live_publishable_key: e.target.value }))}
                    autoComplete="off"
                  />
                </div>
                <div className="space-y-2">
                  <Label>Secret key (live) {stripeMeta?.live_secret_configured ? '✓ configurada' : ''}</Label>
                  <Input
                    type="password"
                    value={stripeForm.stripe_live_secret}
                    onChange={(e) => setStripeForm((s) => ({ ...s, stripe_live_secret: e.target.value }))}
                    placeholder="••••••••"
                    autoComplete="new-password"
                  />
                </div>
                <div className="space-y-2 md:col-span-2">
                  <Label>Webhook signing secret (live) {stripeMeta?.live_webhook_secret_configured ? '✓' : ''}</Label>
                  <Input
                    type="password"
                    value={stripeForm.stripe_live_webhook_secret}
                    onChange={(e) => setStripeForm((s) => ({ ...s, stripe_live_webhook_secret: e.target.value }))}
                    autoComplete="new-password"
                  />
                </div>
              </div>

              <div className="grid gap-4 md:grid-cols-2">
                <div className="space-y-2">
                  <Label>Publishable key (test)</Label>
                  <Input
                    value={stripeForm.stripe_test_publishable_key}
                    onChange={(e) => setStripeForm((s) => ({ ...s, stripe_test_publishable_key: e.target.value }))}
                    autoComplete="off"
                  />
                </div>
                <div className="space-y-2">
                  <Label>Secret key (test) {stripeMeta?.test_secret_configured ? '✓ configurada' : ''}</Label>
                  <Input
                    type="password"
                    value={stripeForm.stripe_test_secret}
                    onChange={(e) => setStripeForm((s) => ({ ...s, stripe_test_secret: e.target.value }))}
                    autoComplete="new-password"
                  />
                </div>
                <div className="space-y-2 md:col-span-2">
                  <Label>Webhook signing secret (test) {stripeMeta?.test_webhook_secret_configured ? '✓' : ''}</Label>
                  <Input
                    type="password"
                    value={stripeForm.stripe_test_webhook_secret}
                    onChange={(e) => setStripeForm((s) => ({ ...s, stripe_test_webhook_secret: e.target.value }))}
                    autoComplete="new-password"
                  />
                </div>
              </div>

              <div className="space-y-2">
                <Label>Faixas de comissão (JSON)</Label>
                <textarea
                  className="border-input bg-background ring-offset-background placeholder:text-muted-foreground focus-visible:ring-ring flex min-h-[120px] w-full rounded-md border px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-offset-2"
                  value={stripeForm.commission_tiers_json}
                  onChange={(e) => setStripeForm((s) => ({ ...s, commission_tiers_json: e.target.value }))}
                  spellCheck={false}
                />
              </div>

              <div className="flex gap-2">
                <Button type="button" onClick={() => void handleSaveStripe()} disabled={savingStripe}>
                  {savingStripe ? <Loader2 className="mr-2 size-4 animate-spin" /> : null}
                  Guardar Stripe
                </Button>
                <Button type="button" variant="outline" onClick={() => void loadStripe()}>
                  Recarregar
                </Button>
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="mercado_pago" className="mt-6 space-y-6">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Mercado Pago</CardTitle>
              <CardDescription>Public key visível no cliente; access token e segredo de webhook cifrados na BD.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-6">
              <div className="flex flex-wrap gap-2">
                <Button
                  type="button"
                  size="sm"
                  variant={mpForm.mp_mode === 'production' ? 'default' : 'outline'}
                  onClick={() => setMpForm((s) => ({ ...s, mp_mode: 'production' }))}
                >
                  Produção
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant={mpForm.mp_mode === 'test' ? 'default' : 'outline'}
                  onClick={() => setMpForm((s) => ({ ...s, mp_mode: 'test' }))}
                >
                  Teste
                </Button>
              </div>

              <div className="grid gap-4 md:grid-cols-2">
                <div className="space-y-2">
                  <Label>Public key (produção)</Label>
                  <Input
                    value={mpForm.production_public_key}
                    onChange={(e) => setMpForm((s) => ({ ...s, production_public_key: e.target.value }))}
                    autoComplete="off"
                  />
                </div>
                <div className="space-y-2">
                  <Label>
                    Access token (produção) {mpMeta?.production_access_token_configured ? '✓' : ''}
                  </Label>
                  <Input
                    type="password"
                    value={mpForm.production_access_token}
                    onChange={(e) => setMpForm((s) => ({ ...s, production_access_token: e.target.value }))}
                    autoComplete="new-password"
                  />
                </div>
                <div className="space-y-2 md:col-span-2">
                  <Label>
                    Webhook secret (produção) {mpMeta?.production_webhook_secret_configured ? '✓' : ''}
                  </Label>
                  <Input
                    type="password"
                    value={mpForm.production_webhook_secret}
                    onChange={(e) => setMpForm((s) => ({ ...s, production_webhook_secret: e.target.value }))}
                    autoComplete="new-password"
                  />
                </div>
              </div>

              <div className="grid gap-4 md:grid-cols-2">
                <div className="space-y-2">
                  <Label>Public key (teste)</Label>
                  <Input
                    value={mpForm.test_public_key}
                    onChange={(e) => setMpForm((s) => ({ ...s, test_public_key: e.target.value }))}
                    autoComplete="off"
                  />
                </div>
                <div className="space-y-2">
                  <Label>Access token (teste) {mpMeta?.test_access_token_configured ? '✓' : ''}</Label>
                  <Input
                    type="password"
                    value={mpForm.test_access_token}
                    onChange={(e) => setMpForm((s) => ({ ...s, test_access_token: e.target.value }))}
                    autoComplete="new-password"
                  />
                </div>
                <div className="space-y-2 md:col-span-2">
                  <Label>Webhook secret (teste) {mpMeta?.test_webhook_secret_configured ? '✓' : ''}</Label>
                  <Input
                    type="password"
                    value={mpForm.test_webhook_secret}
                    onChange={(e) => setMpForm((s) => ({ ...s, test_webhook_secret: e.target.value }))}
                    autoComplete="new-password"
                  />
                </div>
              </div>

              <div className="flex gap-2">
                <Button type="button" onClick={() => void handleSaveMp()} disabled={savingMp}>
                  {savingMp ? <Loader2 className="mr-2 size-4 animate-spin" /> : null}
                  Guardar Mercado Pago
                </Button>
                <Button type="button" variant="outline" onClick={() => void loadMp()}>
                  Recarregar
                </Button>
              </div>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  );
}
