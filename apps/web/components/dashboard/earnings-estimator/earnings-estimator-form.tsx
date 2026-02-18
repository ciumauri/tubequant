'use client'

import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Loader2, Target, TrendingUp } from 'lucide-react'
import { EARNINGS_COUNTRIES } from './types'

interface EarningsEstimatorFormProps {
  channelId: string
  setChannelId: (v: string) => void
  countryCode: string
  setCountryCode: (v: string) => void
  period: 'monthly' | 'annual'
  setPeriod: (v: 'monthly' | 'annual') => void
  loading: boolean
  error: string | null
  onEstimate: () => void
}

export function EarningsEstimatorForm({
  channelId,
  setChannelId,
  countryCode,
  setCountryCode,
  period,
  setPeriod,
  loading,
  error,
  onEstimate,
}: EarningsEstimatorFormProps) {
  return (
    <Card className="border-border" data-slot="earnings-estimator-form">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Target className="size-4 text-foreground" />
          <span className="text-sm font-medium text-foreground">Configurar Estimativa</span>
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="space-y-2">
          <Label htmlFor="channel-id">ID do Canal do YouTube</Label>
          <Input
            id="channel-id"
            placeholder="UC..."
            value={channelId}
            onChange={(e) => setChannelId(e.target.value)}
            className="font-mono"
          />
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div className="space-y-2">
            <Label htmlFor="country">País</Label>
            <select
              id="country"
              value={countryCode}
              onChange={(e) => setCountryCode(e.target.value)}
              className="rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
            >
              {EARNINGS_COUNTRIES.map((country) => (
                <option key={country.code} value={country.code}>
                  {country.name}
                </option>
              ))}
            </select>
          </div>

          <div className="space-y-2">
            <Label htmlFor="period">Período</Label>
            <select
              id="period"
              value={period}
              onChange={(e) => setPeriod(e.target.value as 'monthly' | 'annual')}
              className="rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
            >
              <option value="monthly">Mensal</option>
              <option value="annual">Anual</option>
            </select>
          </div>
        </div>

        <Button onClick={onEstimate} disabled={loading} className="w-full">
          {loading ? (
            <>
              <Loader2 className="mr-2 size-4 animate-spin" />
              Calculando...
            </>
          ) : (
            <>
              <TrendingUp className="mr-2 size-4" />
              Calcular Estimativa
            </>
          )}
        </Button>

        {error && (
          <Alert>
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        )}
      </CardContent>
    </Card>
  )
}
