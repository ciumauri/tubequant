'use client'

import { useEffect, useRef, useState } from 'react'
import { Loader2, Copy, Check } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Label } from '@/components/ui/label'
import { Input } from '@/components/ui/input'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Dialog, DialogContent } from '@/components/ui/dialog'
import {
  createMercadoPagoPixPlanPayment,
  pollBillingCheckoutSession,
  type PlanName,
} from '@/lib/api/billing'
import { toast } from '@/lib/utils/toast'
import { t } from '@/lib/i18n/translate'

type Step = 'details' | 'confirm'

export interface BillingMpPixFlowProps {
  planId: PlanName
  planTitle: string
  /** Valor mensal do plano em BRL com ponto decimal (ex. 97.00), igual ao backend. */
  transactionAmountBrl: string
  defaultEmail: string
  onClose: () => void
  onPaid: () => void
}

export function BillingMpPixFlow({
  planId,
  planTitle,
  transactionAmountBrl,
  defaultEmail,
  onClose,
  onPaid,
}: BillingMpPixFlowProps) {
  const [step, setStep] = useState<Step>('details')
  const [email, setEmail] = useState(defaultEmail)
  const [fullName, setFullName] = useState('')
  const [taxId, setTaxId] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [pixOpen, setPixOpen] = useState(false)
  const [pixQrB64, setPixQrB64] = useState('')
  const [pixCopiaCola, setPixCopiaCola] = useState('')
  const [sessionId, setSessionId] = useState<string | null>(null)
  const [copied, setCopied] = useState(false)
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null)

  const amount = transactionAmountBrl
  const amountLabel = amount.replace('.', ',')

  useEffect(() => {
    return () => {
      if (pollRef.current) clearInterval(pollRef.current)
    }
  }, [])

  useEffect(() => {
    if (!pixOpen || !sessionId) return

    const tick = async () => {
      try {
        const r = await pollBillingCheckoutSession(sessionId)
        if (r.status === 'fulfilled') {
          if (pollRef.current) clearInterval(pollRef.current)
          pollRef.current = null
          setPixOpen(false)
          toast.success(t('billing.pixPaid', 'Pagamento confirmado!'))
          onPaid()
          onClose()
        }
      } catch {
        // tolerante — webhook pode atrasar
      }
    }

    void tick()
    pollRef.current = setInterval(() => void tick(), 2500)

    return () => {
      if (pollRef.current) clearInterval(pollRef.current)
      pollRef.current = null
    }
  }, [pixOpen, sessionId, onPaid, onClose])

  const handleAdvance = () => {
    const em = email.trim()
    const name = fullName.trim()
    const doc = taxId.trim()
    if (!em || !name || !doc) {
      toast.error(t('billing.pixFillAll', 'Preencha e-mail, nome completo e CPF ou CNPJ.'))
      return
    }
    if (name.length < 2) {
      toast.error(t('billing.pixNameShort', 'Informe o nome do pagador.'))
      return
    }
    setStep('confirm')
  }

  const handlePay = async () => {
    setSubmitting(true)
    try {
      const res = await createMercadoPagoPixPlanPayment({
        plan_name: planId,
        transaction_amount: amount,
        payer_email: email.trim(),
        payer_full_name: fullName.trim(),
        payer_tax_id: taxId.trim(),
        description: `TubeQuant - plano ${planTitle}`,
      })
      setSessionId(res.checkout_session_id)
      setPixCopiaCola(res.qr_code || '')
      setPixQrB64(res.qr_code_base64 || '')
      setPixOpen(true)
    } catch (e) {
      toast.error(e instanceof Error ? e.message : t('billing.pixCreateError', 'Erro ao gerar PIX'))
    } finally {
      setSubmitting(false)
    }
  }

  const qrImgSrc =
    pixQrB64 && (pixQrB64.startsWith('data:') ? pixQrB64 : `data:image/png;base64,${pixQrB64}`)

  const copyCode = async () => {
    if (!pixCopiaCola) return
    try {
      await navigator.clipboard.writeText(pixCopiaCola)
      setCopied(true)
      toast.success(t('billing.pixCopied', 'Código copiado'))
      setTimeout(() => setCopied(false), 2000)
    } catch {
      toast.error(t('billing.pixCopyError', 'Não foi possível copiar'))
    }
  }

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
                  onChange={(e) => setEmail(e.target.value)}
                />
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
                  placeholder="000.000.000-00"
                  value={taxId}
                  onChange={(e) => setTaxId(e.target.value)}
                />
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
              <div className="rounded-lg border bg-muted/30 p-4 text-sm space-y-2">
                <div className="flex justify-between">
                  <span className="text-muted-foreground">{t('billing.planLabel', 'Plano')}</span>
                  <span className="font-medium">{planTitle}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-muted-foreground">{t('billing.pixEmail', 'E-mail')}</span>
                  <span className="truncate max-w-[60%]">{email}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-muted-foreground">{t('billing.pixPayer', 'Pagador')}</span>
                  <span className="text-right">{fullName}</span>
                </div>
                <div className="flex justify-between text-base font-semibold pt-2 border-t border-border">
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
        onOpenChange={setPixOpen}
        title={t('billing.pixDialogTitle', 'Código PIX gerado')}
        description={t(
          'billing.pixDialogHint',
          'Conclua no app do banco com o QR ou copia e cola. O plano ativa após confirmação.'
        )}
        preventCloseOnLoading={submitting}
        loading={submitting}
      >
        <DialogContent className="space-y-4">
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
              <Button type="button" className="w-full gap-2" variant="default" onClick={() => void copyCode()}>
                {copied ? <Check className="size-4" /> : <Copy className="size-4" />}
                {t('billing.pixCopyBtn', 'Copiar código')}
              </Button>
            </div>
          ) : null}
          <p className="text-xs text-muted-foreground text-center">
            {t('billing.pixWaitWebhook', 'Aguardando confirmação do pagamento…')}
          </p>
        </DialogContent>
      </Dialog>
    </>
  )
}
