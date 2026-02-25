'use client'

import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Loader2, Target, TrendingUp } from 'lucide-react'
import { useLocale } from '@/lib/contexts/locale-context'
import { t } from '@/lib/i18n/translate'

interface EarningsEstimatorFormProps {
  channelId: string
  setChannelId: (v: string) => void
  period: 'monthly' | 'annual'
  setPeriod: (v: 'monthly' | 'annual') => void
  loading: boolean
  error: string | null
  onEstimate: () => void
}

const selectClass =
  'w-full min-h-11 rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring focus:ring-offset-2 focus:ring-offset-background transition-shadow'

export function EarningsEstimatorForm({
  channelId,
  setChannelId,
  period,
  setPeriod,
  loading,
  error,
  onEstimate,
}: EarningsEstimatorFormProps) {
  useLocale()
  return (
    <div
      className="rounded-2xl border border-border bg-surface-raised p-4 shadow-sm transition-all duration-200 sm:p-5 sm:shadow-md md:p-6 hover:border-brand/15 hover:shadow-lg"
      style={{ width: '100%' }}
      data-slot="earnings-estimator-form"
    >
      <div className="flex items-center gap-2.5">
        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-primary-glow">
          <Target className="size-4 text-brand" />
        </div>
        <h3 className="text-base font-semibold tracking-tight text-foreground sm:text-lg">
          {t('pages.earnings.configureEstimate', 'Configurar Estimativa')}
        </h3>
      </div>
      <div className="mt-5 space-y-4 sm:mt-6 sm:space-y-5">
        <div className="grid grid-cols-1 gap-4 md:grid-cols-[1fr_auto] md:items-end">
          <div className="space-y-2">
            <Label htmlFor="channel-id" className="text-foreground/90">
              {t('pages.earnings.channelIdLabel', 'ID do Canal do YouTube')}
            </Label>
            <Input
              id="channel-id"
              placeholder={t('pages.earnings.channelIdPlaceholder', 'UC... ou URL do canal (ex: youtube.com/@CazeTV)')}
              value={channelId}
              onChange={(e) => setChannelId(e.target.value)}
              className="min-h-11 font-mono text-sm"
            />
          </div>
          <div className="space-y-2 md:w-36">
            <Label htmlFor="period" className="text-foreground/90">
              {t('pages.earnings.periodLabel', 'Período')}
            </Label>
            <select
              id="period"
              value={period}
              onChange={(e) => setPeriod(e.target.value as 'monthly' | 'annual')}
              className={selectClass}
              aria-label={t('pages.earnings.periodLabel', 'Período')}
            >
              <option value="monthly">{t('pages.earnings.monthly', 'Mensal')}</option>
              <option value="annual">{t('pages.earnings.annual', 'Anual')}</option>
            </select>
          </div>
        </div>

        <Button
          onClick={onEstimate}
          disabled={loading}
          className="h-11 w-full text-sm font-medium sm:h-12 sm:text-base"
        >
          {loading ? (
            <>
              <Loader2 className="mr-2 size-4 animate-spin" />
              {t('pages.earnings.calculating', 'Calculando...')}
            </>
          ) : (
            <>
              <TrendingUp className="mr-2 size-5" />
              {t('pages.earnings.calculateEstimate', 'Calcular Estimativa')}
            </>
          )}
        </Button>

        {error && (
          <Alert className="mt-1">
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        )}
      </div>
    </div>
  )
}
