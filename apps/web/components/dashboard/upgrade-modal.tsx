'use client'

import { Dialog } from '@/components/ui/dialog'
import { Button } from '@/components/ui/button'
import { Link } from '@/components/link'
import { t } from '@/lib/i18n/translate'
import { Rocket, Lock, ChevronRight, Mail } from 'lucide-react'

export interface LaunchLimitInfo {
  plan: string
  limit: number
  current: number
  /** Próximo plano com checkout (creator/pro). Ausente no Pro no teto — só Enterprise por contato. */
  upgrade_to?: string | null
}

interface UpgradeModalProps {
  open: boolean
  onClose: () => void
  limitInfo: LaunchLimitInfo | null
  onArchive?: () => void
}

const PLAN_LABELS: Record<string, string> = {
  starter: 'Starter',
  creator: 'Creator',
  pro: 'Pro',
  enterprise: 'Enterprise',
}

const PLAN_SLOTS: Record<string, number> = {
  starter: 1,
  creator: 3,
  pro: 10,
  enterprise: 999,
}

/** Planos que podem ser contratados na página de billing (Pro é o último online). */
function canCheckoutUpgradeTarget(upgradeTo: string | null | undefined): boolean {
  if (upgradeTo == null || upgradeTo === '') return false
  const u = upgradeTo.toLowerCase()
  return u === 'creator' || u === 'starter' || u === 'pro'
}

export function UpgradeModal({ open, onClose, limitInfo, onArchive }: UpgradeModalProps) {
  if (!open || !limitInfo) return null

  const currentPlanLabel = PLAN_LABELS[limitInfo.plan] ?? limitInfo.plan
  const targetKey = limitInfo.upgrade_to?.toLowerCase()
  const upgradePlanLabel = targetKey ? (PLAN_LABELS[targetKey] ?? limitInfo.upgrade_to) : ''
  const upgradeSlots = targetKey ? (PLAN_SLOTS[targetKey] ?? '?') : '?'
  const showBillingCta = canCheckoutUpgradeTarget(limitInfo.upgrade_to)

  return (
    <Dialog open={open} onOpenChange={(v) => !v && onClose()}>
      <div className="fixed inset-0 z-50 flex items-center justify-center">
        <div
          className="absolute inset-0 bg-black/50 backdrop-blur-sm"
          onClick={onClose}
          aria-hidden="true"
        />

        <div className="relative z-10 mx-4 w-full max-w-md rounded-2xl border border-border bg-background p-6 shadow-2xl">
          <div className="mx-auto mb-4 flex size-14 items-center justify-center rounded-full bg-yellow-100 dark:bg-yellow-900/30">
            <Lock className="size-7 text-yellow-600 dark:text-yellow-400" />
          </div>

          <h2 className="text-center text-xl font-bold text-foreground">
            {t('upgradeModal.title', 'Limite de Slots Atingido')}
          </h2>

          <p className="mt-2 text-center text-sm text-muted-foreground">
            {t(
              'upgradeModal.descGeneric',
              'Seu plano permite um número limitado de lançamentos ativos ao mesmo tempo. Faça upgrade para liberar mais slots ou arquive um lançamento para liberar espaço.'
            )}
          </p>

          <p className="mt-2 text-center text-xs text-muted-foreground">
            {t('upgradeModal.currentPlanLine', 'Plano atual: {{plan}}')
              .replace('{{plan}}', currentPlanLabel)}
          </p>

          <div className="mt-6 rounded-xl border border-yellow-200 bg-yellow-50 p-4 dark:border-yellow-800 dark:bg-yellow-900/20">
            <div className="flex items-start gap-3">
              <Rocket className="mt-0.5 size-5 shrink-0 text-yellow-600 dark:text-yellow-400" />
              <p className="text-sm font-medium text-foreground">
                {showBillingCta ? (
                  <>
                    {t(
                      'upgradeModal.upgradeCtaIntro',
                      'Faça upgrade para o plano {{plan}} e gerencie até {{slots}} canais em paralelo.'
                    )
                      .replace('{{plan}}', upgradePlanLabel)
                      .replace('{{slots}}', String(upgradeSlots))}
                  </>
                ) : (
                  <>
                    {t(
                      'upgradeModal.enterpriseOnlyHint',
                      'Você já está no maior plano com assinatura pela plataforma (Pro). Para mais capacidade, o plano Enterprise é sob consulta.'
                    )}
                  </>
                )}
              </p>
            </div>
          </div>

          <div className="mt-6 flex flex-col gap-2">
            {showBillingCta ? (
              <Button
                className="w-full gap-2"
                onClick={() => {
                  onClose()
                  window.location.href = '/dashboard/billing'
                }}
              >
                {t('upgradeModal.upgradeBtn', 'Liberar Novos Slots')}
                <ChevronRight className="size-4" />
              </Button>
            ) : (
              <Button className="w-full gap-2" asChild>
                <Link href="/contact" onClick={() => onClose()}>
                  <Mail className="size-4" />
                  {t('upgradeModal.contactSalesBtn', 'Falar com vendas (Enterprise)')}
                </Link>
              </Button>
            )}

            {onArchive && (
              <Button
                variant="outline"
                className="w-full"
                onClick={() => {
                  onClose()
                  onArchive()
                }}
              >
                {t('upgradeModal.archiveBtn', 'Arquivar um lançamento existente')}
              </Button>
            )}

            <button
              type="button"
              className="mt-1 text-sm text-muted-foreground underline-offset-4 hover:underline"
              onClick={onClose}
            >
              {t('upgradeModal.cancelBtn', 'Cancelar')}
            </button>
          </div>
        </div>
      </div>
    </Dialog>
  )
}
