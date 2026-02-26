'use client'

import { Button } from '@/components/ui/button'
import { Label } from '@/components/ui/label'
import { Switch } from '@/components/ui/switch'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Loader2, Shield } from 'lucide-react'
import { useLocale } from '@/lib/contexts/locale-context'
import { t } from '@/lib/i18n/translate'
import { getStatusIcon } from './utils'

export interface SourceCardProps {
  title: string
  icon: React.ReactNode
  enabled: boolean
  onEnabledChange: (enabled: boolean) => void
  status: string
  statusMessage?: string
  testing: boolean
  onTest: () => void
  children?: React.ReactNode
  'data-slot'?: string
}

export function SourceCard({
  title,
  icon,
  enabled,
  onEnabledChange,
  status,
  statusMessage,
  testing,
  onTest,
  children,
  'data-slot': dataSlot,
}: SourceCardProps) {
  useLocale()
  return (
    <div
      className="rounded-xl border border-border bg-surface/50 p-5"
      data-slot={dataSlot}
    >
      <div className="flex items-center gap-2">
        {icon}
        <span className="text-sm font-medium text-foreground">{title}</span>
      </div>
      <div className="mt-4 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <Label htmlFor={`enabled-${title.replace(/\s+/g, '-').toLowerCase()}`} className="min-w-0">
            {t('hybridData.enableSource', 'Habilitar {{source}}').replace('{{source}}', title)}
          </Label>
          <Switch
            id={`enabled-${title.replace(/\s+/g, '-').toLowerCase()}`}
            checked={enabled}
            onCheckedChange={onEnabledChange}
          />
        </div>

        {enabled && children}

        <Button
          onClick={onTest}
          disabled={testing}
          variant="outline"
          className="w-full"
        >
          {testing ? (
            <>
              <Loader2 className="mr-2 size-4 animate-spin" />
              {t('hybridData.testing', 'Testando…')}
            </>
          ) : (
            <>
              <Shield className="mr-2 size-4" />
              {t('hybridData.testConnection', 'Testar Conexão')}
            </>
          )}
        </Button>

        {status !== 'unknown' && (
          <Alert>
            <AlertDescription className="flex items-center gap-2">
              {getStatusIcon(status)}
              <span>
                {status === 'success' || status === 'active'
                  ? t('hybridData.connectedSuccess', '{{source}} conectado com sucesso!').replace('{{source}}', title)
                  : status === 'error'
                  ? statusMessage || t('hybridData.connectionError', 'Erro na conexão')
                  : statusMessage || status}
              </span>
            </AlertDescription>
          </Alert>
        )}
      </div>
    </div>
  )
}
