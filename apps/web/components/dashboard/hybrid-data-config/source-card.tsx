'use client'

import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Label } from '@/components/ui/label'
import { Switch } from '@/components/ui/switch'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Loader2, Shield } from 'lucide-react'
import type { DataSourceConfig } from './types'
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
  console.log(`SourceCard ${title} - status: ${status}, message: ${statusMessage}`)
  
  return (
    <Card className="border-border" data-slot={dataSlot}>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          {icon}
          <span className="text-foreground">{title}</span>
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <Label htmlFor={`enabled-${title.replace(/\s+/g, '-').toLowerCase()}`} className="min-w-0">
            Habilitar {title}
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
              Testando...
            </>
          ) : (
            <>
              <Shield className="mr-2 size-4" />
              Testar Conexão
            </>
          )}
        </Button>

        {status !== 'unknown' && (
          <Alert>
            <AlertDescription className="flex items-center gap-2">
              {getStatusIcon(status)}
              <span>
                {status === 'success' || status === 'active'
                  ? `${title} conectado com sucesso!`
                  : status === 'error'
                  ? statusMessage || 'Erro na conexão'
                  : statusMessage || status}
              </span>
            </AlertDescription>
          </Alert>
        )}
      </CardContent>
    </Card>
  )
}
