'use client';

import { useEffect, useRef, useState } from 'react';
import { useRouter } from 'next/navigation';
import { Loader2, Copy, Check, Building2 } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Label } from '@/components/ui/label';
import { Input } from '@/components/ui/input';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Dialog, DialogContent } from '@/components/ui/dialog';
import {
  createMercadoPagoPixPlanPayment,
  pollBillingCheckoutSession,
  type BillingInterval,
  type PlanName,
} from '@/lib/api/billing';
import { toast } from '@/lib/utils/toast';
import { t } from '@/lib/i18n/translate';
import { cn } from '@/lib/utils';
import {
  digitsOnlyTaxId,
  maskBrTaxIdInput,
  validateBrTaxId,
} from '@/lib/utils/br-tax-id';

type Step = 'details' | 'confirm';

export interface BillingMpPixFlowProps {
  planId: PlanName;
  planTitle: string;
  /** Valor a cobrar em BRL com ponto decimal (mensal ou anual 10×), alinhado ao backend. */
  transactionAmountBrl: string;
  billingInterval?: BillingInterval;
  defaultEmail: string;
  onClose: () => void;
  onPaid: () => void;
}

export function BillingMpPixFlow({
  planId,
  planTitle,
  transactionAmountBrl,
  billingInterval = 'month',
  defaultEmail,
  onClose,
  onPaid,
}: BillingMpPixFlowProps) {
  const router = useRouter();
  const [step, setStep] = useState<Step>('details');
  const [email, setEmail] = useState(defaultEmail);
  const [fullName, setFullName] = useState('');
  const [taxId, setTaxId] = useState('');
  const [taxIdError, setTaxIdError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [pixOpen, setPixOpen] = useState(false);
  const [pixQrB64, setPixQrB64] = useState('');
  const [pixCopiaCola, setPixCopiaCola] = useState('');
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const isAwaitingBank = Boolean(pixOpen && sessionId);

  const emailLocked = Boolean(defaultEmail?.trim());
  const amount = transactionAmountBrl;
  const amountLabel = amount.replace('.', ',');

  useEffect(() => {
    return () => {
      if (pollRef.current) clearInterval(pollRef.current);
    };
  }, []);

  useEffect(() => {
    if (!pixOpen || !sessionId) return;

    const tick = async () => {
      try {
        const r = await pollBillingCheckoutSession(sessionId);
        if (r.status === 'fulfilled') {
          if (pollRef.current) clearInterval(pollRef.current);
          pollRef.current = null;
          setPixOpen(false);
          toast.success(
            t('billing.pixSuccessTitle', 'Pagamento confirmado — bem-vindo ao próximo nível!'),
            {
              description: t(
                'billing.pixSuccessEpic',
                'Seu plano já está ativo. Novos slots liberados para você escalar.'
              ),
              duration: 6000,
            }
          );
          onPaid();
          router.push('/dashboard');
          onClose();
        }
      } catch {
        /* webhook pode atrasar — continua a polling */
      }
    };

    void tick();
    pollRef.current = setInterval(() => void tick(), 2500);

    return () => {
      if (pollRef.current) clearInterval(pollRef.current);
      pollRef.current = null;
    };
  }, [pixOpen, sessionId, onPaid, onClose, router, t]);

  const runTaxValidation = (masked: string) => {
    const d = digitsOnlyTaxId(masked);
    if (d.length === 0) {
      setTaxIdError(null);
      return;
    }
    if (d.length < 11) {
      setTaxIdError(null);
      return;
    }
    if (d.length === 11) {
      setTaxIdError(validateBrTaxId(masked) ? null : t('billing.pixTaxInvalid', 'CPF ou CNPJ inválido.'));
      return;
    }
    if (d.length < 14) {
      setTaxIdError(
        t('billing.pixTaxIncompleteCnpj', 'Digite o CNPJ completo (14 dígitos).')
      );
      return;
    }
    setTaxIdError(validateBrTaxId(masked) ? null : t('billing.pixTaxInvalid', 'CPF ou CNPJ inválido.'));
  };

  const handleTaxChange = (raw: string) => {
    const masked = maskBrTaxIdInput(raw);
    setTaxId(masked);
    runTaxValidation(masked);
  };

  const handleAdvance = () => {
    const em = email.trim();
    const name = fullName.trim();
    const docDigits = digitsOnlyTaxId(taxId);
    if (!em || !name || !docDigits) {
      toast.error(t('billing.pixFillAll', 'Preencha e-mail, nome completo e CPF ou CNPJ.'));
      return;
    }
    if (name.length < 2) {
      toast.error(t('billing.pixNameShort', 'Informe o nome do pagador.'));
      return;
    }
    if (!validateBrTaxId(taxId)) {
      setTaxIdError(t('billing.pixTaxInvalid', 'CPF ou CNPJ inválido. Verifique os dígitos.'));
      toast.error(t('billing.pixTaxInvalid', 'CPF ou CNPJ inválido. Verifique os dígitos.'));
      return;
    }
    setTaxIdError(null);
    setStep('confirm');
  };

  const handlePay = async () => {
    setSubmitting(true);
    try {
      const res = await createMercadoPagoPixPlanPayment({
        plan_name: planId,
        transaction_amount: amount,
        payer_email: email.trim(),
        payer_full_name: fullName.trim(),
        payer_tax_id: digitsOnlyTaxId(taxId),
        description: `TubeQuant - plano ${planTitle}`,
        billing_interval: billingInterval,
      });
      setSessionId(res.checkout_session_id);
      setPixCopiaCola(res.qr_code || '');
      setPixQrB64(res.qr_code_base64 || '');
      setPixOpen(true);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : t('billing.pixCreateError', 'Erro ao gerar PIX'));
    } finally {
      setSubmitting(false);
    }
  };

  const qrImgSrc =
    pixQrB64 && (pixQrB64.startsWith('data:') ? pixQrB64 : `data:image/png;base64,${pixQrB64}`);

  const copyCode = async () => {
    if (!pixCopiaCola) return;
    try {
      await navigator.clipboard.writeText(pixCopiaCola);
      setCopied(true);
      toast.success(t('billing.pixCopied', 'Código copiado'));
      setTimeout(() => setCopied(false), 2000);
    } catch {
      toast.error(t('billing.pixCopyError', 'Não foi possível copiar'));
    }
  };

  return (
    <>
      <Card className="card-neon border-primary/20">
        <CardHeader>
          <CardTitle className="text-lg">
            {step === 'details'
              ? t('billing.pixDetailsTitle', 'Detalhes do pagamento')
              : t('billing.pixConfirmTitle', 'Confirmação de compra')}
          </CardTitle>
          <CardDescription>
            {step === 'details'
              ? t(
                  'billing.pixDetailsHint',
                  'Nome e CPF/CNPJ são obrigatórios para o Mercado Pago (PIX).'
                )
              : t('billing.pixConfirmHint', 'Confira antes de gerar o código PIX.')}
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {step === 'details' ? (
            <>
              <div className="space-y-2">
                <Label htmlFor="pix-email">{t('billing.pixEmail', 'E-mail')}</Label>
                <Input
                  id="pix-email"
                  type="email"
                  autoComplete="email"
                  value={email}
                  readOnly={emailLocked}
                  onChange={(e) => setEmail(e.target.value)}
                  className={cn(emailLocked && 'cursor-default bg-muted/40')}
                />
                {emailLocked ? (
                  <p className="text-xs text-muted-foreground">
                    {t('billing.pixEmailLocked', 'E-mail da sua conta (não editável).')}
                  </p>
                ) : null}
              </div>
              <div className="space-y-2">
                <Label htmlFor="pix-name">{t('billing.pixFullNameLabel', 'Nome completo')}</Label>
                <Input
                  id="pix-name"
                  autoComplete="name"
                  placeholder="Maria Silva"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="pix-doc">{t('billing.pixTaxLabel', 'CPF ou CNPJ')}</Label>
                <Input
                  id="pix-doc"
                  inputMode="numeric"
                  autoComplete="off"
                  placeholder="000.000.000-00 ou 00.000.000/0001-00"
                  value={taxId}
                  onChange={(e) => handleTaxChange(e.target.value)}
                  onBlur={() => runTaxValidation(taxId)}
                  className={cn(taxIdError && 'border-destructive')}
                  aria-invalid={Boolean(taxIdError)}
                />
                {taxIdError ? <p className="text-xs text-destructive">{taxIdError}</p> : null}
              </div>
              <div className="flex flex-wrap gap-2 pt-2">
                <Button type="button" variant="outline" onClick={onClose}>
                  {t('common.cancel', 'Cancelar')}
                </Button>
                <Button type="button" onClick={handleAdvance}>
                  {t('billing.pixNext', 'Avançar')}
                </Button>
              </div>
            </>
          ) : (
            <>
              <div className="space-y-2 rounded-lg border bg-muted/30 p-4 text-sm">
                <div className="flex justify-between">
                  <span className="text-muted-foreground">{t('billing.planLabel', 'Plano')}</span>
                  <span className="font-medium">{planTitle}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-muted-foreground">{t('billing.pixEmail', 'E-mail')}</span>
                  <span className="max-w-[60%] truncate">{email}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-muted-foreground">{t('billing.pixPayer', 'Pagador')}</span>
                  <span className="text-right">{fullName}</span>
                </div>
                <div className="flex justify-between border-t border-border pt-2 text-base font-semibold">
                  <span>{t('billing.total', 'Total')}</span>
                  <span>R$ {amountLabel}</span>
                </div>
              </div>
              <div className="flex flex-wrap gap-2">
                <Button type="button" variant="outline" onClick={() => setStep('details')}>
                  {t('billing.pixBack', 'Voltar')}
                </Button>
                <Button type="button" onClick={() => void handlePay()} disabled={submitting}>
                  {submitting ? <Loader2 className="size-4 animate-spin" /> : null}
                  {t('billing.pixPay', 'Pagar')} R$ {amountLabel}
                </Button>
              </div>
            </>
          )}
        </CardContent>
      </Card>

      <Dialog
        open={pixOpen}
        onOpenChange={(open) => {
          if (!open && !isAwaitingBank) setPixOpen(false);
        }}
        title={t('billing.pixDialogTitle', 'Código PIX gerado')}
        description={t(
          'billing.pixDialogHint',
          'Conclua no app do banco com o QR ou copia e cola. Confirmamos o pagamento automaticamente.'
        )}
        preventCloseOnLoading={isAwaitingBank}
        loading={false}
        className="max-w-md"
      >
        <DialogContent className="relative space-y-4">
          {isAwaitingBank ? (
            <div className="flex flex-col gap-2 rounded-xl border border-primary/35 bg-primary/10 px-4 py-3">
              <div className="flex items-center gap-3">
                <div className="flex size-11 shrink-0 items-center justify-center rounded-full bg-primary/20">
                  <Loader2 className="size-6 animate-spin text-brand" />
                </div>
                <div className="min-w-0 flex-1">
                  <p className="text-sm font-semibold text-foreground">
                    {t('billing.pixAwaitBankLine', 'Aguardando confirmação do banco…')}
                  </p>
                  <p className="mt-0.5 flex items-start gap-1.5 text-xs text-muted-foreground">
                    <Building2 className="mt-0.5 size-3.5 shrink-0" />
                    {t(
                      'billing.pixPollingSafe',
                      'Não feche esta janela. Ao confirmar, você será levado ao dashboard.'
                    )}
                  </p>
                </div>
              </div>
            </div>
          ) : null}

          {qrImgSrc ? (
            <div className="flex justify-center">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={qrImgSrc} alt="QR PIX" className="max-h-56 w-56 object-contain" />
            </div>
          ) : null}
          <p className="text-center text-lg font-semibold">R$ {amountLabel}</p>
          {pixCopiaCola ? (
            <div className="space-y-2">
              <Label>{t('billing.pixCopiaCola', 'Código PIX (copia e cola)')}</Label>
              <Input readOnly value={pixCopiaCola} className="font-mono text-xs" />
              <Button
                type="button"
                className="w-full gap-2"
                variant="default"
                onClick={() => void copyCode()}
              >
                {copied ? <Check className="size-4" /> : <Copy className="size-4" />}
                {t('billing.pixCopyBtn', 'Copiar código')}
              </Button>
            </div>
          ) : null}
        </DialogContent>
      </Dialog>
    </>
  );
}
