'use client'

import {
  Search,
  TrendingUp,
  TrendingDown,
  Users,
  Video,
  BarChart3,
  ArrowUpRight,
  Flame,
  Eye,
  Loader2,
  Filter,
  Star,
  Target,
  DollarSign,
  Zap,
  ExternalLink,
  ChevronDown,
} from 'lucide-react'
import { useState, useEffect, useCallback } from 'react'
import { cn } from '@/lib/utils'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Progress } from '@/components/ui/progress'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { 
  getNiches, 
  getSubnichesByNicheId,
  getVideoFormatsBySubnicheId,
  type NicheWithScore,
  type SubnicheWithScore,
  type VideoFormat
} from '@/lib/api/starter'
import { VideosEmAlta } from '@/components/dashboard/videos-em-alta'
import { toast } from '@/lib/utils/toast'

const SCORE_COLORS = {
  high: 'text-green-600 bg-green-50 dark:text-green-400 dark:bg-green-900/20',
  medium: 'text-yellow-600 bg-yellow-50 dark:text-yellow-400 dark:bg-yellow-900/20',
  low: 'text-red-600 bg-red-50 dark:text-red-400 dark:bg-red-900/20',
}

const getScoreColor = (score: number) => {
  if (score >= 70) return SCORE_COLORS.high
  if (score >= 50) return SCORE_COLORS.medium
  return SCORE_COLORS.low
}

const getScoreLabel = (score: number) => {
  if (score >= 70) return 'Alto'
  if (score >= 50) return 'Médio'
  return 'Baixo'
}

export function NicheExplorer() {
  const [searchQuery, setSearchQuery] = useState('')
  const [sortBy, setSortBy] = useState<'score' | 'growth' | 'competition' | 'monetization'>('score')
  const [category, setCategory] = useState<string>('all')
  const [minScore, setMinScore] = useState<string>('0')
  
  const [niches, setNiches] = useState<NicheWithScore[]>([])
  const [subniches, setSubniches] = useState<SubnicheWithScore[]>([])
  const [videoFormats, setVideoFormats] = useState<VideoFormat[]>([])
  
  const [loading, setLoading] = useState(true)
  const [loadingSubniches, setLoadingSubniches] = useState(false)
  const [loadingFormats, setLoadingFormats] = useState(false)
  
  const [selectedNiche, setSelectedNiche] = useState<NicheWithScore | null>(null)
  const [selectedSubniche, setSelectedSubniche] = useState<SubnicheWithScore | null>(null)
  const [expandedNiche, setExpandedNiche] = useState<number | null>(null)
  
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(0)
  const [hasMore, setHasMore] = useState(true)

  const categories = [
    { value: 'all', label: 'Todas as Categorias' },
    { value: 'Tecnologia', label: 'Tecnologia' },
    { value: 'Finanças', label: 'Finanças' },
    { value: 'Saúde e Bem-Estar', label: 'Saúde e Bem-Estar' },
    { value: 'Educação', label: 'Educação' },
    { value: 'Entretenimento', label: 'Entretenimento' },
    { value: 'Culinária', label: 'Culinária' },
    { value: 'Viagens', label: 'Viagens' },
    { value: 'Moda e Beleza', label: 'Moda e Beleza' },
  ]

  const fetchNiches = useCallback(async (reset = true) => {
    if (reset) {
      setLoading(true)
      setPage(0)
      setNiches([])
    }
    
    try {
      const params = {
        limit: 20,
        offset: reset ? 0 : page * 20,
        category: category === 'all' ? undefined : category,
        min_score: minScore === '0' ? undefined : parseFloat(minScore),
      }
      
      const response = await getNiches(params)
      
      if (reset) {
        setNiches(response.niches)
      } else {
        setNiches(prev => [...prev, ...response.niches])
      }
      
      setTotal(response.total)
      setHasMore(response.niches.length === 20)
    } catch (error) {
      toast.error('Erro ao carregar nichos', {
        description: error instanceof Error ? error.message : 'Tente novamente mais tarde.',
      })
    } finally {
      setLoading(false)
    }
  }, [category, minScore, page])

  const fetchSubniches = async (nicheId: number) => {
    setLoadingSubniches(true)
    try {
      const response = await getSubnichesByNicheId(nicheId, { limit: 50 })
      setSubniches(response.subniches)
    } catch (error) {
      toast.error('Erro ao carregar subnichos', {
        description: error instanceof Error ? error.message : 'Tente novamente mais tarde.',
      })
    } finally {
      setLoadingSubniches(false)
    }
  }

  const fetchVideoFormats = async (subnicheId: number) => {
    setLoadingFormats(true)
    try {
      const response = await getVideoFormatsBySubnicheId(subnicheId, { limit: 20 })
      setVideoFormats(response.formats)
    } catch (error) {
      toast.error('Erro ao carregar formatos de vídeo', {
        description: error instanceof Error ? error.message : 'Tente novamente mais tarde.',
      })
    } finally {
      setLoadingFormats(false)
    }
  }

  const handleNicheClick = (niche: NicheWithScore) => {
    setSelectedNiche(niche)
    setExpandedNiche(expandedNiche === niche.id ? null : niche.id)
    
    if (expandedNiche !== niche.id) {
      fetchSubniches(niche.id)
      setSelectedSubniche(null)
      setVideoFormats([])
    }
  }

  const handleSubnicheClick = (subniche: SubnicheWithScore) => {
    setSelectedSubniche(subniche)
    fetchVideoFormats(subniche.id)
  }

  const sortedNiches = [...niches].sort((a, b) => {
    const sa = a.score ?? 0
    const sb = b.score ?? 0
    if (a.score == null && b.score == null) return 0
    switch (sortBy) {
      case 'score':
        return sb - sa
      case 'growth':
        return (b.growth_score ?? 0) - (a.growth_score ?? 0)
      case 'competition':
        return (a.competition_score ?? 0) - (b.competition_score ?? 0)
      case 'monetization':
        return (b.monetization_score ?? 0) - (a.monetization_score ?? 0)
      default:
        return 0
    }
  })

  const filteredNiches = sortedNiches.filter(niche =>
    niche.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
    niche.description?.toLowerCase().includes(searchQuery.toLowerCase())
  )

  useEffect(() => {
    fetchNiches()
  }, [fetchNiches])

  const loadMore = () => {
    setPage(prev => prev + 1)
    fetchNiches(false)
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-bold">Explorador de Nichos</h2>
          <p className="text-muted-foreground">
            Descubra os melhores nichos para começar no YouTube
          </p>
        </div>
        <Button className="gap-2">
          <Zap className="h-4 w-4" />
          Starter AI
        </Button>
      </div>

      {/* Vídeos em alta por nicho — sucessos para leigos */}
      <VideosEmAlta />

      {/* Filters */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Filter className="h-5 w-5" />
            Filtros
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
            <div className="space-y-2">
              <label className="text-sm font-medium">Buscar</label>
              <div className="relative">
                <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 h-4 w-4 text-muted-foreground" />
                <Input
                  placeholder="Buscar nichos..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="pl-10"
                />
              </div>
            </div>

            <div className="space-y-2">
              <label className="text-sm font-medium">Categoria</label>
              <Select value={category} onValueChange={setCategory}>
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {categories.map(cat => (
                    <SelectItem key={cat.value} value={cat.value}>
                      {cat.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-2">
              <label className="text-sm font-medium">Score Mínimo</label>
              <Select value={minScore} onValueChange={setMinScore}>
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="0">Todos</SelectItem>
                  <SelectItem value="50">50+ pontos</SelectItem>
                  <SelectItem value="60">60+ pontos</SelectItem>
                  <SelectItem value="70">70+ pontos</SelectItem>
                  <SelectItem value="80">80+ pontos</SelectItem>
                </SelectContent>
              </Select>
            </div>

            <div className="space-y-2">
              <label className="text-sm font-medium">Ordenar por</label>
              <Select value={sortBy} onValueChange={(value: any) => setSortBy(value)}>
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="score">Score Geral</SelectItem>
                  <SelectItem value="growth">Potencial de Crescimento</SelectItem>
                  <SelectItem value="competition">Menor Competição</SelectItem>
                  <SelectItem value="monetization">Potencial de Monetização</SelectItem>
                </SelectContent>
              </Select>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Results Summary */}
      <div className="flex items-center justify-between">
        <p className="text-sm text-muted-foreground">
          Mostrando {filteredNiches.length} de {total} nichos
        </p>
        <div className="flex items-center gap-2">
          <Badge variant="outline" className="gap-1">
            <Star className="h-3 w-3" />
            Score: {getScoreLabel(parseFloat(minScore) || 0)}
          </Badge>
          {category !== 'all' && (
            <Badge variant="outline">{category}</Badge>
          )}
        </div>
      </div>

      {/* Niches Grid */}
      {loading ? (
        <div className="flex items-center justify-center py-12">
          <Loader2 className="h-8 w-8 animate-spin" />
        </div>
      ) : (
        <div className="grid gap-4">
          {filteredNiches.map((niche) => (
            <Card key={niche.id} className="overflow-hidden">
              <CardContent className="p-0">
                <div
                  className="p-6 cursor-pointer hover:bg-muted/50 transition-colors"
                  onClick={() => handleNicheClick(niche)}
                >
                  <div className="flex items-start justify-between">
                    <div className="flex-1">
                      <div className="flex items-center gap-2 mb-2">
                        <h3 className="font-semibold text-lg">{niche.name}</h3>
                        {niche.score != null && (
                          <Badge className={getScoreColor(niche.score)}>
                            {niche.score.toFixed(1)} - {getScoreLabel(niche.score)}
                          </Badge>
                        )}
                      </div>
                      
                      {niche.description && (
                        <p className="text-muted-foreground mb-4">{niche.description}</p>
                      )}

                      {niche.score != null && (
                        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                          <div className="text-center">
                            <div className="text-2xl font-bold text-green-600">
                              {niche.score.toFixed(1)}
                            </div>
                            <div className="text-xs text-muted-foreground">Score Geral</div>
                          </div>
                          <div className="text-center">
                            <div className="text-2xl font-bold text-blue-600">
                              {(niche.growth_score ?? 0).toFixed(1)}
                            </div>
                            <div className="text-xs text-muted-foreground">Crescimento</div>
                          </div>
                          <div className="text-center">
                            <div className="text-2xl font-bold text-purple-600">
                              {(niche.monetization_score ?? 0).toFixed(1)}
                            </div>
                            <div className="text-xs text-muted-foreground">Monetização</div>
                          </div>
                          <div className="text-center">
                            <div className="text-2xl font-bold text-orange-600">
                              {(niche.competition_score ?? 0).toFixed(1)}
                            </div>
                            <div className="text-xs text-muted-foreground">Competição</div>
                          </div>
                        </div>
                      )}
                    </div>
                    
                    <ChevronDown
                      className={cn(
                        "h-5 w-5 text-muted-foreground transition-transform",
                        expandedNiche === niche.id && "rotate-180"
                      )}
                    />
                  </div>
                </div>

                {/* Expanded Content - Subniches */}
                {expandedNiche === niche.id && (
                  <div className="border-t bg-muted/30 p-6">
                    <h4 className="font-medium mb-4">Subnichos</h4>
                    
                    {loadingSubniches ? (
                      <div className="flex items-center justify-center py-8">
                        <Loader2 className="h-6 w-6 animate-spin" />
                      </div>
                    ) : (
                      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
                        {subniches.map((subniche) => (
                          <Card
                            key={subniche.id}
                            className={cn(
                              "cursor-pointer transition-all hover:shadow-md",
                              selectedSubniche?.id === subniche.id && "ring-2 ring-brand"
                            )}
                            onClick={() => handleSubnicheClick(subniche)}
                          >
                            <CardContent className="p-4">
                              <div className="flex items-start justify-between mb-2">
                                <h5 className="font-medium">{subniche.name}</h5>
                                {subniche.score != null && (
                                  <Badge variant="secondary" className="text-xs">
                                    {subniche.score.toFixed(1)}
                                  </Badge>
                                )}
                              </div>
                              
                              {subniche.score != null && (
                                <div className="space-y-1">
                                  <div className="flex items-center justify-between text-xs">
                                    <span className="text-muted-foreground">Crescimento</span>
                                    <span className="font-medium">
                                      {(subniche.growth_score ?? 0).toFixed(1)}
                                    </span>
                                  </div>
                                  <div className="flex items-center justify-between text-xs">
                                    <span className="text-muted-foreground">Monetização</span>
                                    <span className="font-medium">
                                      {(subniche.monetization_score ?? 0).toFixed(1)}
                                    </span>
                                  </div>
                                  <Progress
                                    value={subniche.score}
                                    className="h-1 mt-2"
                                  />
                                </div>
                              )}
                            </CardContent>
                          </Card>
                        ))}
                      </div>
                    )}
                  </div>
                )}

                {/* Video Formats */}
                {selectedSubniche && expandedNiche === niche.id && (
                  <div className="border-t bg-muted/30 p-6">
                    <h4 className="font-medium mb-4">Formatos de Vídeo</h4>
                    
                    {loadingFormats ? (
                      <div className="flex items-center justify-center py-8">
                        <Loader2 className="h-6 w-6 animate-spin" />
                      </div>
                    ) : (
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                        {videoFormats.map((format) => (
                          <Card key={format.id}>
                            <CardContent className="p-4">
                              <h5 className="font-medium mb-2">{format.name}</h5>
                              {format.hook_template && (
                                <p className="text-sm text-muted-foreground mb-3">
                                  {format.hook_template}
                                </p>
                              )}
                              <div className="space-y-2">
                                {format.recommended_duration_seconds != null && (
                                  <div className="text-xs text-muted-foreground">
                                    Duração sugerida: {Math.round(format.recommended_duration_seconds / 60)} min
                                  </div>
                                )}
                                {format.structure_json && Object.keys(format.structure_json).length > 0 && (
                                  <div>
                                    <span className="text-xs font-medium text-muted-foreground">Estrutura:</span>
                                    <p className="text-sm mt-1">
                                      {typeof format.structure_json === 'object'
                                        ? JSON.stringify(format.structure_json)
                                        : String(format.structure_json)}
                                    </p>
                                  </div>
                                )}
                                {format.cta_template && (
                                  <div>
                                    <span className="text-xs font-medium text-muted-foreground">CTA:</span>
                                    <p className="text-sm mt-1">{format.cta_template}</p>
                                  </div>
                                )}
                              </div>
                            </CardContent>
                          </Card>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {/* Load More */}
      {!loading && hasMore && (
        <div className="flex justify-center">
          <Button onClick={loadMore} variant="outline">
            Carregar Mais
          </Button>
        </div>
      )}
    </div>
  )
}
