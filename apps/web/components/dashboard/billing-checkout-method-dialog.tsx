'use client';

import { CreditCard, Wallet } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Dialog, DialogContent } from '@/components/ui/dialog';
import { formatPlanPriceBrl, type BillingInterval } from '@/lib/api/billing';
import { t } from '@/lib/i18n/translate';

export interface BillingCheckoutMethodDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  planName: string;
  amountDot: string;
  billingInterval: BillingInterval;
  onChooseStripe: () => void;
  onChoosePix: () => void;
  /** Bloqueia botões durante redirect Stripe / estado de loading externo. */
  disabled?: boolean;
}

export function BillingCheckoutMethodDialog({
  open,
  onOpenChange,
  planName,
  amountDot,
  billingInterval,
  onChooseStripe,
  onChoosePix,
  disabled = false,
}: BillingCheckoutMethodDialogProps) {
  const priceLabel = formatPlanPriceBrl(amountDot);
  const periodLabel =
    billingInterval === 'year'
      ? t('billing.perYear', '/ ano')
      : t('billing.perMonth', '/ mês');

  return (
    <Dialog
      open={open}
      onOpenChange={onOpenChange}
      title={t('billing.checkoutMethodTitle', 'Concluir assinatura')}
      description={t(
        'billing.checkoutMethodSubtitle',
        'Escolha como prefere finalizar o pagamento do plano que selecionou.'
      )}
      className="max-w-md"
    >
      <DialogContent className="space-y-5">
        <div className="rounded-xl border border-primary/25 bg-primary/5 px-4 py-3 text-center">
          <p className="text-xs font-medium uppercase tracking-wide text-brand">{planName}</p>
          <p className="mt-1 text-2xl font-bold text-foreground">{priceLabel}</p>
          <p className="mt-0.5 text-xs text-muted-foreground">{periodLabel}</p>
          {billingInterval === 'year' ? (
            <p className="mt-1 text-[11px] leading-snug text-emerald-600 dark:text-emerald-400">
              {t(
                'billing.annualCheckoutHint',
                'Cobrança anual — equivalente a 10 meses (2 meses grátis).'
              )}
            </p>
          ) : null}
        </div>

        <p className="text-center text-sm text-muted-foreground">
          {t(
            'billing.presumptiveSaleHint',
            'Você já escolheu o plano — agora só falta como pagar.'
          )}
        </p>

        <div className="flex flex-col gap-3">
          <Button
            type="button"
            size="lg"
            className="h-12 w-full gap-2 text-base font-semibold"
            disabled={disabled}
            onClick={() => {
              onChooseStripe();
              onOpenChange(false);
            }}
          >
            <CreditCard className="size-5" />
            {t('billing.payWithCardStripe', 'Cartão — redirecionar para checkout seguro')}
          </Button>
          <Button
            type="button"
            size="lg"
            variant="outline"
            className="h-12 w-full gap-2 border-primary/40 text-base font-semibold hover:bg-primary/10"
            disabled={disabled}
            onClick={() => {
              onChoosePix();
              onOpenChange(false);
            }}
          >
            <Wallet className="size-5" />
            {t('billing.payWithPixMp', 'PIX — Mercado Pago')}
          </Button>
        </div>

        <button
          type="button"
          className="w-full text-center text-xs text-muted-foreground underline-offset-4 hover:underline"
          onClick={() => onOpenChange(false)}
        >
          {t('common.cancel', 'Cancelar')}
        </button>
      </DialogContent>
    </Dialog>
  );
}
