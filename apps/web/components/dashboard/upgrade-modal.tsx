'use client'

import { Dialog } from '@/components/ui/dialog'
import { Button } from '@/components/ui/button'
import { t } from '@/lib/i18n/translate'
import { Rocket, Lock, ChevronRight } from 'lucide-react'

export interface LaunchLimitInfo {
  plan: string
  limit: number
  current: number
  upgrade_to: string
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

export function UpgradeModal({ open, onClose, limitInfo, onArchive }: UpgradeModalProps) {
  if (!open || !limitInfo) return null

  const currentPlanLabel = PLAN_LABELS[limitInfo.plan] ?? limitInfo.plan
  const upgradePlanLabel = PLAN_LABELS[limitInfo.upgrade_to] ?? limitInfo.upgrade_to
  const upgradeSlots = PLAN_SLOTS[limitInfo.upgrade_to] ?? '?'

  return (
    <Dialog open={open} onOpenChange={(v) => !v && onClose()}>
      <div className="fixed inset-0 z-50 flex items-center justify-center">
        {/* Overlay */}
        <div
          className="absolute inset-0 bg-black/50 backdrop-blur-sm"
          onClick={onClose}
          aria-hidden="true"
        />

        {/* Modal */}
        <div className="relative z-10 mx-4 w-full max-w-md rounded-2xl border border-border bg-background p-6 shadow-2xl">
          {/* Icon */}
          <div className="mx-auto mb-4 flex size-14 items-center justify-center rounded-full bg-yellow-100 dark:bg-yellow-900/30">
            <Lock className="size-7 text-yellow-600 dark:text-yellow-400" />
          </div>

          {/* Title */}
          <h2 className="text-center text-xl font-bold text-foreground">
            {t('upgradeModal.title', 'Limite de lançamentos atingido')}
          </h2>

          {/* Description */}
          <p className="mt-2 text-center text-sm text-muted-foreground">
            {t(
              'upgradeModal.desc',
              `Tu já tens ${limitInfo.current} lançamento${limitInfo.current > 1 ? 's' : ''} em curso (limite do plano ${currentPlanLabel}: ${limitInfo.limit} slot${limitInfo.limit > 1 ? 's' : ''}).`,
              { current: limitInfo.current, plan: currentPlanLabel, limit: limitInfo.limit }
            )}
          </p>

          {/* Upgrade CTA */}
          <div className="mt-6 rounded-xl border border-yellow-200 bg-yellow-50 p-4 dark:border-yellow-800 dark:bg-yellow-900/20">
            <div className="flex items-center gap-3">
              <Rocket className="size-5 shrink-0 text-yellow-600 dark:text-yellow-400" />
              <p className="text-sm font-medium text-foreground">
                {t(
                  'upgradeModal.upgradeCta',
                  `Faz o upgrade para o plano ${upgradePlanLabel} e gere até ${upgradeSlots} canais simultaneamente.`,
                  { plan: upgradePlanLabel, slots: upgradeSlots }
                )}
              </p>
            </div>
          </div>

          {/* Actions */}
          <div className="mt-6 flex flex-col gap-2">
            <Button
              className="w-full gap-2"
              onClick={() => {
                onClose()
                window.location.href = '/dashboard/billing'
              }}
            >
              {t('upgradeModal.upgradeBtn', `Fazer upgrade para ${upgradePlanLabel}`, { plan: upgradePlanLabel })}
              <ChevronRight className="size-4" />
            </Button>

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
