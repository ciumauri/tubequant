'use client'

import { useState, useEffect, useCallback } from 'react'
import {
  Search,
  Plus,
  ArrowUpRight,
  ExternalLink,
  Users,
  Eye,
  Star,
  X,
  Loader2,
  Trash2,
  RefreshCw,
} from 'lucide-react'
import { cn } from '@/lib/utils'
import {
  listChannels,
  addChannel,
  removeChannel,
  refreshChannel,
  updateChannel,
  parseChannelId,
  type Channel,
} from '@/lib/api/channels'
import { useAuth } from '@/lib/contexts/auth-context'
import { useRouter } from 'next/navigation'
import { autoCategorizeChannel } from '@/lib/utils/category-auto'
import { toast } from '@/lib/utils/toast'
import { API_BASE_URL } from '@/lib/api/config'
import { getScrapedNiches, getScrapedSubniches, type ScrapedNicheItem, type ScrapedSubnicheItem } from '@/lib/api/dashboard'
import { getStoredToken } from '@/lib/api/auth'

const YOUTUBE_CHANNEL_URL = 'https://www.youtube.com/channel/'

function formatSubCount(n: number | null): string {
  if (n == null) return '—'
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`
  if (n >= 1_000) return `${(n / 1_000).toFixed(1)}K`
  return n.toLocaleString('pt-BR')
}

// Função para buscar nichos do scraper
async function getScrapedNichesLocal(): Promise<string[]> {
  const token = getStoredToken()
  const headers: HeadersInit = { 'Content-Type': 'application/json' }
  if (token) headers['Authorization'] = `Bearer ${token}`
  
  const response = await fetch(`${API_BASE_URL}/api/dashboard/scraped-videos/niches`, {
    method: 'GET',
    headers,
  })
  
  if (!response.ok) {
    return []
  }
  
  const scrapedNiches = await response.json()
  return scrapedNiches.map((niche: ScrapedNicheItem) => niche.source)
}

function formatViewCount(n: number | null): string {
  if (n == null) return '—'
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`
  if (n >= 1_000) return `${(n / 1_000).toFixed(1)}K`
  return n.toLocaleString('pt-BR')
}

export function RastreadorCanais() {
  const { user, isLoading } = useAuth()
  const router = useRouter()
  const [channels, setChannels] = useState<Channel[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [searchQuery, setSearchQuery] = useState('')
  const [modalOpen, setModalOpen] = useState(false)
  const [addInput, setAddInput] = useState('')
  const [addCategory, setAddCategory] = useState('')
  const [addLoading, setAddLoading] = useState(false)
  const [addError, setAddError] = useState<string | null>(null)
  const [scrapedNiches, setScrapedNiches] = useState<ScrapedNicheItem[]>([])
  const [categoriesLoading, setCategoriesLoading] = useState(false)
  const [removingId, setRemovingId] = useState<string | null>(null)
  const [refreshingId, setRefreshingId] = useState<string | null>(null)
  const [updatingCategoryId, setUpdatingCategoryId] = useState<string | null>(null)

  const fetchChannels = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const data = await listChannels()
      setChannels(data)
    } catch (e) {
      const msg = e instanceof Error ? e.message : 'Erro ao carregar canais'
      setError(msg)
      toast.error('Erro ao carregar canais', { description: msg })
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    fetchChannels()
  }, [fetchChannels])

  // Carregar nichos do scraper
  useEffect(() => {
    const loadScrapedNiches = async () => {
      setCategoriesLoading(true)
      try {
        const niches = await getScrapedNiches()
        setScrapedNiches(niches)
      } catch (error) {
        console.error('Erro ao carregar nichos do scraper:', error)
      } finally {
        setCategoriesLoading(false)
      }
    }
    
    loadScrapedNiches()
  }, [])

  const filteredChannels = channels.filter(
    (ch) =>
      (ch.title ?? ch.id).toLowerCase().includes(searchQuery.toLowerCase()) ||
      (ch.custom_url ?? ch.id).toLowerCase().includes(searchQuery.toLowerCase())
  )

  // Nichos já usados nos canais (para o select)
  const existingCategories = Array.from(new Set(
    channels
      .map(ch => ch.category)
      .filter((cat): cat is string => cat != null)
  ));

  // Combinar categorias existentes com nichos do scraper
  const allCategories = Array.from(new Set([
    ...existingCategories,
    ...scrapedNiches.map(n => n.source)
  ])).sort();

  const avgBaseline =
    channels.length > 0
      ? channels.reduce((acc, ch) => acc + (ch.avg_views_baseline ?? 0), 0) / channels.length
      : 0

  const totalViews7d = channels.reduce((acc, ch) => acc + (ch.views_gained_7d ?? 0), 0)
  const channelsGrowing = channels.filter((ch) => (ch.subscribers_gained_7d ?? 0) > 0).length

  const handleAddChannel = async (e: React.FormEvent) => {
    e.preventDefault()
    const channelId = parseChannelId(addInput)
    if (!channelId) {
      setAddError('Informe o ID do canal (ex: UC...) ou a URL do canal no YouTube.')
      return
    }
    setAddError(null)
    setAddLoading(true)
    try {
      // Se não foi selecionado nicho manualmente, tentar detectar automaticamente
      const category = addCategory.trim() || null;
      let autoCategory = null;
      
      // Para obter o título do canal, precisamos fazer uma requisição extra ou usar o ID como fallback
      // Por ora, vamos usar o ID como base para categorização automática
      if (!category) {
        autoCategory = autoCategorizeChannel(addInput);
      }
      
      const finalCategory = category || autoCategory;
      
      await addChannel(channelId, finalCategory)
      const categoryMsg = finalCategory && !category ? ` (nicho: ${finalCategory})` : '';
      toast.success(`Canal adicionado${categoryMsg}`, { 
        description: `O canal foi adicionado ao rastreamento.${categoryMsg ? ' Nicho detectado automaticamente.' : ''}` 
      });
      setModalOpen(false)
      setAddInput('')
      fetchChannels()
    } catch (e) {
      const msg = e instanceof Error ? e.message : 'Erro ao adicionar canal'
      setAddError(msg)
      toast.error('Erro ao adicionar canal', { description: msg })
    } finally {
      setAddLoading(false)
    }
  }

  const handleRefresh = async (channelId: string) => {
    setRefreshingId(channelId)
    try {
      await refreshChannel(channelId)
      toast.success('Dados atualizados', { description: 'Título, thumbnail e inscritos foram atualizados.' })
      fetchChannels()
    } catch (e) {
      const msg = e instanceof Error ? e.message : 'Erro ao atualizar'
      toast.error('Erro ao atualizar canal', { description: msg })
    } finally {
      setRefreshingId(null)
    }
  }

  const handleCategoryChange = async (channelId: string, category: string) => {
    setUpdatingCategoryId(channelId)
    try {
      await updateChannel(channelId, { category: category || null })
      toast.success('Nicho atualizado')
      fetchChannels()
    } catch (e) {
      const msg = e instanceof Error ? e.message : 'Erro ao atualizar nicho'
      toast.error('Erro ao atualizar nicho', { description: msg })
    } finally {
      setUpdatingCategoryId(null)
    }
  }

  const handleRemove = async (channelId: string) => {
    if (!confirm('Remover este canal do rastreamento?')) return
    setRemovingId(channelId)
    try {
      await removeChannel(channelId)
      toast.success('Canal removido')
      fetchChannels()
    } catch (e) {
      const msg = e instanceof Error ? e.message : 'Erro ao remover'
      toast.error('Erro ao remover canal', { description: msg })
    } finally {
      setRemovingId(null)
    }
  }

  return (
    <div data-slot="rastreador-canais-page" className="flex flex-col gap-6">
      {/* Modal Adicionar Canal */}
      {modalOpen && (
        <div
          data-slot="modal-overlay"
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4"
          onClick={() => !addLoading && setModalOpen(false)}
          onKeyDown={(e) => e.key === 'Escape' && !addLoading && setModalOpen(false)}
          role="dialog"
          aria-modal="true"
          aria-labelledby="modal-title"
        >
          <div
            data-slot="modal-content"
            className="w-full max-w-md rounded-xl border border-border bg-surface-raised p-6 shadow-lg"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between">
              <h2 id="modal-title" className="text-lg font-semibold text-foreground">
                Adicionar canal
              </h2>
              <button
                type="button"
                onClick={() => !addLoading && setModalOpen(false)}
                className="rounded-lg p-2 text-foreground-subtle hover:bg-accent hover:text-foreground"
                aria-label="Fechar"
              >
                <X className="size-5" />
              </button>
            </div>
            <p className="mt-1 text-sm text-foreground-subtle">
              Cole o ID do canal (ex: UC...) ou a URL do canal no YouTube.
            </p>
            <form onSubmit={handleAddChannel} className="mt-4 flex flex-col gap-3">
              <div className="flex flex-col gap-1.5">
                <label htmlFor="add-category" className="text-xs font-medium text-foreground-subtle">
                  Nicho do canal (opcional)
                </label>
                <select
                  id="add-category"
                  value={addCategory}
                  onChange={(e) => setAddCategory(e.target.value)}
                  className="rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
                  disabled={addLoading || categoriesLoading}
                >
                  <option value="">
                    {categoriesLoading ? 'Carregando...' : 'Nenhuma'}
                  </option>
                  {allCategories.map((cat) => (
                    <option key={cat} value={cat}>{cat}</option>
                  ))}
                </select>
              </div>
              <div className="flex flex-col gap-1.5">
                <label htmlFor="add-input" className="text-xs font-medium text-foreground-subtle">
                  ID ou URL do canal
                </label>
              <input
                type="text"
                value={addInput}
                onChange={(e) => {
                  setAddInput(e.target.value)
                  setAddError(null)
                }}
                placeholder="UC... ou https://www.youtube.com/channel/UC..."
                className="rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-ring"
                disabled={addLoading}
                autoFocus
              />
              </div>
              {addError && (
                <p className="text-sm text-destructive" role="alert">
                  {addError}
                </p>
              )}
              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => !addLoading && setModalOpen(false)}
                  className="rounded-lg border border-border px-4 py-2 text-sm font-medium text-foreground hover:bg-accent"
                >
                  Cancelar
                </button>
                <button
                  type="submit"
                  disabled={addLoading}
                  className="flex items-center gap-2 rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-primary-foreground hover:bg-primary/90 disabled:opacity-50"
                >
                  {addLoading ? <Loader2 className="size-4 animate-spin" /> : null}
                  Adicionar
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      <div data-slot="tracker-stats" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div
          data-slot="tracker-stat"
          className="flex items-center gap-4 rounded-xl border border-border bg-surface-raised p-5"
        >
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-primary-glow">
            <Users className="size-5 text-success" />
          </div>
          <div>
            <p className="text-xs font-medium uppercase tracking-wider text-foreground-subtle">Canais Rastreados</p>
            <p className="text-2xl font-bold text-foreground">{loading ? '—' : channels.length}</p>
          </div>
        </div>
        <div
          data-slot="tracker-stat"
          className="flex items-center gap-4 rounded-xl border border-border bg-surface-raised p-5"
        >
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-info/10">
            <ArrowUpRight className="size-5 text-info" />
          </div>
          <div>
            <p className="text-xs font-medium uppercase tracking-wider text-foreground-subtle">VPH Médio Geral</p>
            <p className="text-2xl font-bold text-foreground">
              {loading ? '—' : avgBaseline > 0 ? Math.round(avgBaseline).toLocaleString('pt-BR') : '—'}
            </p>
          </div>
        </div>
        <div
          data-slot="tracker-stat"
          className="flex items-center gap-4 rounded-xl border border-border bg-surface-raised p-5"
        >
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-warning/10">
            <Eye className="size-5 text-warning" />
          </div>
          <div>
            <p className="text-xs font-medium uppercase tracking-wider text-foreground-subtle">Views Semanais</p>
            <p className="text-2xl font-bold text-foreground">
              {loading ? '—' : formatViewCount(totalViews7d)}
            </p>
          </div>
        </div>
        <div
          data-slot="tracker-stat"
          className="flex items-center gap-4 rounded-xl border border-border bg-surface-raised p-5"
        >
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-primary-glow">
            <Star className="size-5 text-success" />
          </div>
          <div>
            <p className="text-xs font-medium uppercase tracking-wider text-foreground-subtle">Em Crescimento</p>
            <p className="text-2xl font-bold text-foreground">
              {loading ? '—' : channelsGrowing}
            </p>
          </div>
        </div>
      </div>

      <div data-slot="tracker-controls" className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="relative max-w-sm flex-1">
          <Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-foreground-subtle" />
          <input
            type="text"
            placeholder="Buscar canais..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="w-full rounded-lg border border-border bg-surface-raised py-2.5 pl-10 pr-4 text-sm text-foreground placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-ring"
          />
        </div>
        <button
          type="button"
          onClick={() => setModalOpen(true)}
          className="flex items-center gap-2 rounded-lg bg-primary px-4 py-2.5 text-sm font-semibold text-primary-foreground transition-colors hover:bg-primary/90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          <Plus className="size-4" />
          Adicionar Canal
        </button>
      </div>

      <div data-slot="channel-table" className="overflow-hidden rounded-xl border border-border bg-surface-raised">
        {error && (
          <div className="border-b border-border bg-destructive/10 px-5 py-3 text-sm text-destructive">
            {error}
          </div>
        )}
        {loading ? (
          <div className="flex flex-col items-center justify-center gap-3 py-16" role="status">
            <Loader2 className="size-8 animate-spin text-brand" />
            <p className="text-sm text-foreground-subtle">Carregando canais...</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[900px]">
              <thead>
                <tr className="border-b border-border">
                  <th className="px-5 py-3 text-left text-[11px] font-semibold uppercase tracking-wider text-foreground-subtle">Canal</th>
                  <th className="px-5 py-3 text-left text-[11px] font-semibold uppercase tracking-wider text-foreground-subtle">Nicho</th>
                  <th className="px-5 py-3 text-right text-[11px] font-semibold uppercase tracking-wider text-foreground-subtle">Inscritos</th>
                  <th className="px-5 py-3 text-right text-[11px] font-semibold uppercase tracking-wider text-foreground-subtle">Views</th>
                  <th className="px-5 py-3 text-right text-[11px] font-semibold uppercase tracking-wider text-foreground-subtle">Vídeos</th>
                  <th className="px-5 py-3 text-right text-[11px] font-semibold uppercase tracking-wider text-foreground-subtle">Cresc. 7d</th>
                  <th className="px-5 py-3 text-right text-[11px] font-semibold uppercase tracking-wider text-foreground-subtle">Ganhos est.</th>
                  <th className="px-5 py-3 text-right text-[11px] font-semibold uppercase tracking-wider text-foreground-subtle">VPH base</th>
                  <th className="px-5 py-3 text-right text-[11px] font-semibold uppercase tracking-wider text-foreground-subtle">Ações</th>
                </tr>
              </thead>
              <tbody>
                {filteredChannels.map((channel, idx) => (
                  <tr
                    key={channel.id}
                    data-slot="channel-row"
                    className={cn(
                      'group transition-colors hover:bg-accent/50',
                      idx !== filteredChannels.length - 1 && 'border-b border-border'
                    )}
                  >
                    <td className="px-5 py-4">
                      <div className="flex items-center gap-3">
                        {channel.thumbnail_url ? (
                          <img
                            src={channel.thumbnail_url}
                            alt=""
                            className="size-10 shrink-0 rounded-full object-cover"
                          />
                        ) : (
                          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-surface-overlay text-xs font-bold text-foreground">
                            {(channel.title ?? channel.id).slice(0, 2).toUpperCase()}
                          </div>
                        )}
                        <div className="min-w-0">
                          <p className="text-sm font-semibold text-foreground truncate max-w-[200px]">
                            {channel.title || channel.id}
                          </p>
                          <p className="text-[11px] text-foreground-subtle">
                            {channel.custom_url || channel.id}
                          </p>
                          <button
                            onClick={() => router.push(`/dashboard/channel/${channel.id}`)}
                            className="mt-1 text-xs text-brand hover:underline"
                          >
                            Ver estatísticas →
                          </button>
                        </div>
                      </div>
                    </td>
                    <td className="px-5 py-4">
                      <select
                        value={channel.category ?? ''}
                        onChange={(e) => handleCategoryChange(channel.id, e.target.value)}
                        disabled={updatingCategoryId === channel.id}
                        className="min-w-[120px] rounded border border-border bg-surface px-2 py-1.5 text-xs text-foreground focus:outline-none focus:ring-2 focus:ring-ring disabled:opacity-50"
                        title="Nicho do canal (usado para CPM e análises)"
                      >
                        <option value="">—</option>
                        {allCategories.map((cat) => (
                          <option key={cat} value={cat}>{cat}</option>
                        ))}
                      </select>
                      {updatingCategoryId === channel.id && (
                        <Loader2 className="ml-1 inline size-3 animate-spin text-foreground-subtle" />
                      )}
                    </td>
                    <td className="px-5 py-4 text-right">
                      <span className="text-sm font-medium tabular-nums text-foreground">
                        {formatSubCount(channel.sub_count)}
                      </span>
                    </td>
                    <td className="px-5 py-4 text-right">
                      <span className="text-sm font-medium tabular-nums text-foreground">
                        {formatViewCount(channel.view_count)}
                      </span>
                    </td>
                    <td className="px-5 py-4 text-right">
                      <span className="text-sm font-medium tabular-nums text-foreground">
                        {channel.video_count != null ? channel.video_count.toLocaleString('pt-BR') : '—'}
                      </span>
                    </td>
                    <td className="px-5 py-4 text-right">
                      <span className="text-xs text-foreground-subtle">
                        {channel.views_gained_7d != null && channel.subscribers_gained_7d != null
                          ? `+${formatViewCount(channel.views_gained_7d)} views / ${channel.subscribers_gained_7d >= 0 ? '+' : ''}${channel.subscribers_gained_7d} insc.`
                          : '—'}
                      </span>
                    </td>
                    <td className="px-5 py-4 text-right">
                      <span className="text-sm font-medium tabular-nums text-foreground">
                        {channel.estimated_earnings_min_usd != null && channel.estimated_earnings_max_usd != null
                          ? `$${channel.estimated_earnings_min_usd} – $${channel.estimated_earnings_max_usd}`
                          : '—'}
                      </span>
                    </td>
                    <td className="px-5 py-4 text-right">
                      <span className="text-sm font-medium tabular-nums text-foreground">
                        {channel.avg_views_baseline != null
                          ? Math.round(channel.avg_views_baseline).toLocaleString('pt-BR')
                          : '—'}
                      </span>
                    </td>
                    <td className="px-5 py-4">
                      <div className="flex items-center justify-end gap-1">
                        <button
                          type="button"
                          onClick={() => handleRefresh(channel.id)}
                          disabled={refreshingId === channel.id}
                          className="rounded-lg p-2 text-foreground-subtle transition-colors hover:bg-surface-overlay hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50"
                          aria-label="Atualizar dados do canal"
                          title="Atualizar título, thumbnail e inscritos"
                        >
                          {refreshingId === channel.id ? (
                            <Loader2 className="size-4 animate-spin" />
                          ) : (
                            <RefreshCw className="size-4" />
                          )}
                        </button>
                        <a
                          href={`${YOUTUBE_CHANNEL_URL}${channel.id}`}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="rounded-lg p-2 text-foreground-subtle transition-colors hover:bg-surface-overlay hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                          aria-label={`Abrir canal no YouTube`}
                        >
                          <ExternalLink className="size-4" />
                        </a>
                        <button
                          type="button"
                          onClick={() => handleRemove(channel.id)}
                          disabled={removingId === channel.id}
                          className="rounded-lg p-2 text-foreground-subtle transition-colors hover:bg-destructive/10 hover:text-destructive focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50"
                          aria-label="Remover canal"
                        >
                          {removingId === channel.id ? (
                            <Loader2 className="size-4 animate-spin" />
                          ) : (
                            <Trash2 className="size-4" />
                          )}
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {!loading && !error && filteredChannels.length === 0 && (
          <div className="flex flex-col items-center gap-3 py-12">
            <Users className="size-8 text-foreground-subtle" />
            <p className="text-sm text-foreground-subtle">
              {channels.length === 0
                ? 'Nenhum canal rastreado. Adicione um canal para começar.'
                : 'Nenhum canal encontrado na busca.'}
            </p>
            {channels.length === 0 && (
              <button
                type="button"
                onClick={() => setModalOpen(true)}
                className="mt-2 flex items-center gap-2 rounded-lg bg-primary px-4 py-2.5 text-sm font-semibold text-primary-foreground"
              >
                <Plus className="size-4" />
                Adicionar Canal
              </button>
            )}
          </div>
        )}
      </div>
    </div>
  )
}
