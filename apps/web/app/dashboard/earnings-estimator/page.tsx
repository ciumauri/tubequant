'use client'

import { useState, useEffect } from 'react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card-simple'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Alert, AlertDescription } from '@/components/ui/alert-simple'
import { Loader2, TrendingUp, DollarSign, Target, Info } from 'lucide-react'
import { toast } from '@/lib/utils/toast'

// Definições locais das interfaces enquanto os módulos não estão disponíveis
interface CPMBenchmark {
  niche: string;
  country_code: string;
  cpm_min: number;
  cpm_avg: number;
  cpm_max: number;
  confidence_level: 'high' | 'medium' | 'low';
}

interface EarningsEstimate {
  channel_id: string;
  period: 'monthly' | 'annual';
  currency: string;
  estimated_views: number;
  earnings: {
    min_usd: number;
    avg_usd: number;
    max_usd: number;
  };
  cpm: {
    min: number;
    avg: number;
    max: number;
  };
  confidence: 'high' | 'medium' | 'low';
  last_updated: string;
}

interface EarningsData {
  estimate: EarningsEstimate | null;
  benchmarks: CPMBenchmark[];
  loading: boolean;
  error: string | null;
}

export function EarningsEstimatorPage() {
  const [channelId, setChannelId] = useState('')
  const [countryCode, setCountryCode] = useState('US')
  const [period, setPeriod] = useState<'monthly' | 'annual'>('monthly')
  const [data, setData] = useState<EarningsData>({
    estimate: null,
    benchmarks: [],
    loading: false,
    error: null
  })

  const countries = [
    { code: 'US', name: 'Estados Unidos' },
    { code: 'BR', name: 'Brasil' },
    { code: 'UK', name: 'Reino Unido' },
    { code: 'CA', name: 'Canadá' },
    { code: 'AU', name: 'Austrália' },
    { code: 'DE', name: 'Alemanha' },
    { code: 'FR', name: 'França' },
    { code: 'ES', name: 'Espanha' },
    { code: 'IT', name: 'Itália' },
    { code: 'MX', name: 'México' },
    { code: 'AR', name: 'Argentina' },
  ]

  const niches = [
    'financas', 'tecnologia', 'entretenimento', 'jogos', 
    'educação', 'beleza', 'moda', 'culinária', 'viagem', 
    'esportes', 'saúde', 'negócios', 'música', 'comédia'
  ]

  const getConfidenceColor = (confidence: string) => {
    switch (confidence) {
      case 'high': return 'bg-green-100 text-green-800 border-green-200'
      case 'medium': return 'bg-yellow-100 text-yellow-800 border-yellow-200'
      case 'low': return 'bg-red-100 text-red-800 border-red-200'
      default: return 'bg-gray-100 text-gray-800 border-gray-200'
    }
  }

  const getConfidenceText = (confidence: string) => {
    switch (confidence) {
      case 'high': return 'Alta'
      case 'medium': return 'Média'
      case 'low': return 'Baixa'
      default: return 'Desconhecida'
    }
  }

  const loadBenchmarks = async () => {
    try {
      // Mock dos benchmarks enquanto a API não está disponível
      const mockBenchmarks: CPMBenchmark[] = [
        {
          niche: 'financas',
          country_code: countryCode,
          cpm_min: 15.0,
          cpm_avg: 25.0,
          cpm_max: 35.0,
          confidence_level: 'high'
        },
        {
          niche: 'tecnologia',
          country_code: countryCode,
          cpm_min: 8.0,
          cpm_avg: 15.0,
          cpm_max: 22.0,
          confidence_level: 'medium'
        }
      ]
      setData(prev => ({ ...prev, benchmarks: mockBenchmarks }))
    } catch (error) {
      console.error('Error loading benchmarks:', error)
    }
  }

  const handleEstimate = async () => {
    if (!channelId.trim()) {
      setData(prev => ({ ...prev, error: 'ID do canal é obrigatório' }))
      return
    }

    setData(prev => ({ ...prev, loading: true, error: null }))

    try {
      // Mock da estimativa enquanto a API não está disponível
      const mockEstimate: EarningsEstimate = {
        channel_id: channelId,
        period,
        currency: 'USD',
        estimated_views: 1000000,
        earnings: {
          min_usd: 15000,
          avg_usd: 25000,
          max_usd: 35000
        },
        cpm: {
          min: 15.0,
          avg: 25.0,
          max: 35.0
        },
        confidence: 'high',
        last_updated: new Date().toISOString()
      }
      
      setData(prev => ({ ...prev, estimate: mockEstimate, loading: false }))
      toast.success('Estimativa calculada com sucesso!')
    } catch (error) {
      const errorMessage = error instanceof Error ? error.message : 'Erro ao calcular estimativa'
      setData(prev => ({ ...prev, error: errorMessage, loading: false }))
      toast.error(errorMessage)
    }
  }

  useEffect(() => {
    loadBenchmarks()
  }, [countryCode])

  const formatCurrency = (value: number) => {
    return new Intl.NumberFormat('en-US', {
      style: 'currency',
      currency: 'USD'
    }).format(value)
  }

  const formatNumber = (value: number) => {
    return new Intl.NumberFormat('en-US').format(value)
  }

  const getBenchmarkForNiche = (niche: string) => {
    return data.benchmarks.find(b => 
      b.niche.toLowerCase() === niche.toLowerCase() && 
      b.country_code === countryCode
    )
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-2">
        <DollarSign className="size-5 text-brand" />
        <h1 className="text-2xl font-bold text-foreground">Estimativa de Ganhos Avançada</h1>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Formulário */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Target className="size-4" />
              Configurar Estimativa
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

            <div className="grid grid-cols-2 gap-4">
              <div className="space-y-2">
                <Label htmlFor="country">País</Label>
                <select
                  id="country"
                  value={countryCode}
                  onChange={(e) => setCountryCode(e.target.value)}
                  className="w-full p-2 border rounded-md"
                >
                  {countries.map(country => (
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
                  className="w-full p-2 border rounded-md"
                >
                  <option value="monthly">Mensal</option>
                  <option value="annual">Anual</option>
                </select>
              </div>
            </div>

            <Button 
              onClick={handleEstimate}
              disabled={data.loading}
              className="w-full"
            >
              {data.loading ? (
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

            {data.error && (
              <Alert>
                <AlertDescription>{data.error}</AlertDescription>
              </Alert>
            )}
          </CardContent>
        </Card>

        {/* Resultados */}
        {data.estimate && (
          <Card>
            <CardHeader>
              <CardTitle>Resultados da Estimativa</CardTitle>
            </CardHeader>
            <CardContent className="space-y-6">
              {/* Resumo */}
              <div className="grid gap-4 md:grid-cols-3">
                <div className="text-center p-4 bg-surface rounded-lg border">
                  <div className="text-2xl font-bold text-brand">
                    {formatCurrency(data.estimate.earnings.avg_usd)}
                  </div>
                  <div className="text-sm text-foreground-subtle">
                    Ganhos {period === 'monthly' ? 'Mensais' : 'Anuais'} (Média)
                  </div>
                </div>

                <div className="text-center p-4 bg-surface rounded-lg border">
                  <div className="text-lg font-semibold text-foreground">
                    {formatNumber(data.estimate.estimated_views)}
                  </div>
                  <div className="text-sm text-foreground-subtle">
                    Views Estimadas {period === 'monthly' ? 'por Mês' : 'por Ano'}
                  </div>
                </div>

                <div className="text-center p-4 bg-surface rounded-lg border">
                  <div className={`text-lg font-semibold px-3 py-1 rounded-full border ${getConfidenceColor(data.estimate.confidence)}`}>
                    {getConfidenceText(data.estimate.confidence)}
                  </div>
                  <div className="text-sm text-foreground-subtle mt-1">
                    Confiança da Estimativa
                  </div>
                </div>
              </div>

              {/* Detalhes dos Ganhos */}
              <div className="space-y-4">
                <h3 className="text-lg font-semibold flex items-center gap-2">
                  <DollarSign className="size-4" />
                  Detalhes dos Ganhos
                </h3>
                
                <div className="grid gap-4 md:grid-cols-2">
                  <div className="space-y-2">
                    <div className="flex justify-between items-center p-3 bg-surface rounded-lg border">
                      <span className="text-foreground-subtle">Mínimo:</span>
                      <span className="font-semibold text-green-600">
                        {formatCurrency(data.estimate.earnings.min_usd)}
                      </span>
                    </div>
                    <div className="flex justify-between items-center p-3 bg-surface rounded-lg border">
                      <span className="text-foreground-subtle">Médio:</span>
                      <span className="font-semibold text-brand">
                        {formatCurrency(data.estimate.earnings.avg_usd)}
                      </span>
                    </div>
                  </div>
                  
                  <div className="space-y-2">
                    <div className="flex justify-between items-center p-3 bg-surface rounded-lg border">
                      <span className="text-foreground-subtle">Máximo:</span>
                      <span className="font-semibold text-blue-600">
                        {formatCurrency(data.estimate.earnings.max_usd)}
                      </span>
                    </div>
                    <div className="flex justify-between items-center p-3 bg-surface rounded-lg border">
                      <span className="text-foreground-subtle">Moeda:</span>
                      <span className="font-semibold">{data.estimate.currency}</span>
                    </div>
                  </div>
                </div>
              </div>

              {/* CPM */}
              <div className="space-y-2">
                <h3 className="text-lg font-semibold">CPM Utilizado</h3>
                <div className="grid gap-2 md:grid-cols-3">
                  <div className="text-center p-3 bg-surface rounded-lg border">
                    <div className="text-sm text-foreground-subtle">Mínimo</div>
                    <div className="font-semibold text-green-600">
                      ${data.estimate.cpm.min.toFixed(2)}
                    </div>
                  </div>
                  <div className="text-center p-3 bg-surface rounded-lg border">
                    <div className="text-sm text-foreground-subtle">Médio</div>
                    <div className="font-semibold text-brand">
                      ${data.estimate.cpm.avg.toFixed(2)}
                    </div>
                  </div>
                  <div className="text-center p-3 bg-surface rounded-lg border">
                    <div className="text-sm text-foreground-subtle">Máximo</div>
                    <div className="font-semibold text-blue-600">
                      ${data.estimate.cpm.max.toFixed(2)}
                    </div>
                  </div>
                </div>
              </div>
            </CardContent>
          </Card>
        )}
      </div>

      {/* Benchmarks */}
      {data.benchmarks.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Info className="size-4" />
              Benchmarks de CPM - {countries.find(c => c.code === countryCode)?.name}
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="space-y-4">
              {niches.map(niche => {
                const benchmark = getBenchmarkForNiche(niche)
                if (!benchmark) return null

                return (
                  <div key={niche} className="flex items-center justify-between p-3 bg-surface rounded-lg border">
                    <span className="capitalize font-medium">{niche}</span>
                    <div className="flex items-center gap-4">
                      <div className="text-right">
                        <div className="text-xs text-foreground-subtle">Mínimo</div>
                        <div className="font-semibold text-green-600">
                          ${benchmark.cpm_min.toFixed(2)}
                        </div>
                      </div>
                      <div className="text-right">
                        <div className="text-xs text-foreground-subtle">Médio</div>
                        <div className="font-semibold text-brand">
                          ${benchmark.cpm_avg.toFixed(2)}
                        </div>
                      </div>
                      <div className="text-right">
                        <div className="text-xs text-foreground-subtle">Máximo</div>
                        <div className="font-semibold text-blue-600">
                          ${benchmark.cpm_max.toFixed(2)}
                        </div>
                      </div>
                      <span className={`px-2 py-1 text-xs rounded-full border ${getConfidenceColor(benchmark.confidence_level)}`}>
                        {getConfidenceText(benchmark.confidence_level)}
                      </span>
                    </div>
                  </div>
                )
              })}
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  )
}

export default EarningsEstimatorPage
