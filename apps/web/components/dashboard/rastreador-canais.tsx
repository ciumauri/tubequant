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
import { Dialog, DialogHeader, DialogContent, DialogFooter } from '@/components/ui/dialog'
import { Button } from '@/components/ui/button'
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
import { useLocale } from '@/lib/contexts/locale-context'
import { t } from '@/lib/i18n/translate'
import { getLastSearch, setLastSearch } from '@/lib/utils/last-search-storage'

const YOUTUBE_CHANNEL_URL = 'https://www.youtube.com/channel/'

function formatSubCount(n: number | null): string {
  if (n == null) return '—'
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`
  if (n >= 1_000) return `${(n / 1_000).toFixed(1)}K`
  return n.toLocaleString('pt-BR')
}

function formatViewCount(n: number | null): string {
  if (n == null) return '—'
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`
  if (n >= 1_000) return `${(n / 1_000).toFixed(1)}K`
  return n.toLocaleString('pt-BR')
}

export function RastreadorCanais() {
  useLocale()
  const { user, isLoading } = useAuth()
  const router = useRouter()
  const [channels, setChannels] = useState<Channel[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [searchQuery, setSearchQuery] = useState('')
  const [modalOpen, setModalOpen] = useState(false)
  const [addInput, setAddInput] = useState('')
  const [addCategory, setAddCategory] = useState<string>('')
  const [addLoading, setAddLoading] = useState(false)
  const [deleteModalOpen, setDeleteModalOpen] = useState(false)
  const [channelToDelete, setChannelToDelete] = useState<string | null>(null)
  const [deleteLoading, setDeleteLoading] = useState(false)
  const [addError, setAddError] = useState<string | null>(null)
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
      const msg = e instanceof Error ? e.message : t('pages.rastreador.loadError', 'Erro ao carregar canais')
      setError(msg)
      toast.error(t('pages.rastreador.loadError', 'Erro ao carregar canais'), { description: msg })
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    fetchChannels()
  }, [fetchChannels])

  // Restaurar última pesquisa
  useEffect(() => {
    const saved = getLastSearch<{ searchQuery?: string }>('rastreador_canais')
    if (saved?.searchQuery) setSearchQuery(saved.searchQuery)
  }, [])

  // Persistir pesquisa ao mudar (debounce)
  useEffect(() => {
    const t = setTimeout(() => {
      setLastSearch('rastreador_canais', { searchQuery })
    }, 400)
    return () => clearTimeout(t)
  }, [searchQuery])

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

  const allCategories = existingCategories.sort();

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
      setAddError(t('rastreadorExt.channelIdRequired', 'Informe o ID do canal (ex: UC...) ou a URL do canal no YouTube.'))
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
      toast.success(t('rastreadorExt.addSuccess', 'Canal adicionado') + categoryMsg, { 
        description: t('rastreadorExt.addSuccessDesc', 'O canal foi adicionado ao rastreamento.') + (categoryMsg ? ' ' + t('rastreadorExt.nicheAutoDetected', 'Nicho detectado automaticamente.') : '')
      });
      setModalOpen(false)
      setAddInput('')
      fetchChannels()
    } catch (e) {
      const msg = e instanceof Error ? e.message : 'Erro ao adicionar canal'
      setAddError(msg)
      toast.error(t('rastreadorExt.addError', 'Erro ao adicionar canal'), { description: msg })
    } finally {
      setAddLoading(false)
    }
  }

  const handleRefresh = async (channelId: string) => {
    setRefreshingId(channelId)
    try {
      await refreshChannel(channelId)
      toast.success(t('pages.rastreador.dataUpdated', 'Dados atualizados'), { description: t('pages.rastreador.dataUpdatedDesc', 'Título, thumbnail e inscritos foram atualizados.') })
      fetchChannels()
    } catch (e) {
      const msg = e instanceof Error ? e.message : t('pages.rastreador.updateError', 'Erro ao atualizar')
      toast.error(t('pages.rastreador.updateChannelError', 'Erro ao atualizar canal'), { description: msg })
    } finally {
      setRefreshingId(null)
    }
  }

  const handleCategoryChange = async (channelId: string, category: string) => {
    setUpdatingCategoryId(channelId)
    try {
      await updateChannel(channelId, { category: category || null })
      toast.success(t('pages.rastreador.nicheUpdated', 'Nicho atualizado'))
      fetchChannels()
    } catch (e) {
      const msg = e instanceof Error ? e.message : t('pages.rastreador.nicheUpdateError', 'Erro ao atualizar nicho')
      toast.error(t('pages.rastreador.nicheUpdateError', 'Erro ao atualizar nicho'), { description: msg })
    } finally {
      setUpdatingCategoryId(null)
    }
  }

  const handleRemove = (channelId: string) => {
    setChannelToDelete(channelId)
    setDeleteModalOpen(true)
  }

  const confirmRemove = async () => {
    if (!channelToDelete) return
    
    setDeleteLoading(true)
    setRemovingId(channelToDelete)
    try {
      await removeChannel(channelToDelete)
      toast.success(t('rastreadorExt.channelRemoved', 'Canal removido'))
      fetchChannels()
      setDeleteModalOpen(false)
      setChannelToDelete(null)
    } catch (e) {
      const msg = e instanceof Error ? e.message : 'Erro ao remover'
      toast.error(t('rastreadorExt.removeError', 'Erro ao remover canal'), { description: msg })
    } finally {
      setRemovingId(null)
      setDeleteLoading(false)
    }
  }

  return (
    <div data-slot="rastreador-canais-page" className="flex flex-col gap-6">
      {/* Modal {t('rastreadorExt.addChannel', 'Adicionar Canal')} */}
      <Dialog
        open={modalOpen}
        onOpenChange={setModalOpen}
        title={t('pages.rastreador.addChannel', 'Adicionar canal')}
        description={t('rastreadorExt.addModalDesc', 'Cole o ID do canal (ex: UC...) ou a URL do canal no YouTube.')}
        preventCloseOnLoading={true}
        loading={addLoading}
      >
        <DialogContent>
          <form onSubmit={handleAddChannel} className="flex flex-col gap-3">
            <div className="flex flex-col gap-1.5">
              <label htmlFor="add-category" className="text-xs font-medium text-foreground-subtle">
                {t('pages.rastreador.nicheOptional', 'Nicho do canal (opcional)')}
              </label>
              <select
                id="add-category"
                value={addCategory}
                onChange={(e) => setAddCategory(e.target.value)}
                className="rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-foreground focus:outline-none focus:ring-2 focus:ring-ring"
                disabled={addLoading}
              >
                <option value="">{t('pages.rastreador.noneOption', 'Nenhuma')}</option>
                {allCategories.map((cat) => (
                  <option key={cat} value={cat}>{cat}</option>
                ))}
              </select>
            </div>
              <div className="flex flex-col gap-1.5">
                <label htmlFor="add-input" className="text-xs font-medium text-foreground-subtle">
                  {t('rastreadorExt.channelIdLabel', 'ID ou URL do canal')}
                </label>
              <input
                type="text"
                value={addInput}
                onChange={(e) => {
                  setAddInput(e.target.value)
                  setAddError(null)
                }}
                placeholder={t('rastreadorExt.addChannelPlaceholder', 'UC... ou https://www.youtube.com/channel/UC...')}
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
                  {t('common.cancel', 'Cancelar')}
                </button>
                <button
                  type="submit"
                  disabled={addLoading}
                  className="flex items-center gap-2 rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-primary-foreground hover:bg-primary/90 disabled:opacity-50"
                >
                  {addLoading ? <Loader2 className="size-4 animate-spin" /> : null}
                  {t('rastreadorExt.addButton', 'Adicionar')}
                </button>
              </div>
            </form>
          </DialogContent>
        </Dialog>

      <div data-slot="tracker-stats" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div
          data-slot="tracker-stat"
          className="flex items-center gap-4 rounded-xl border border-border bg-surface-raised p-5"
        >
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-primary-glow">
            <Users className="size-5 text-success" />
          </div>
          <div>
            <p className="text-xs font-medium uppercase tracking-wider text-foreground-subtle">{t('rastreadorExt.channelsTracked', 'Canais Rastreados')}</p>
            <p className="text-xl font-bold text-foreground">{loading ? '—' : channels.length}</p>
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
            <p className="text-xs font-medium uppercase tracking-wider text-foreground-subtle">{t('rastreadorExt.avgVphGeneral', 'VPH Médio Geral')}</p>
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
            <p className="text-xs font-medium uppercase tracking-wider text-foreground-subtle">{t('rastreadorExt.viewsWeekly', 'Views Semanais')}</p>
            <p className="text-xl font-bold text-foreground">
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
            <p className="text-xs font-medium uppercase tracking-wider text-foreground-subtle">{t('rastreadorExt.inGrowth', 'Em Crescimento')}</p>
            <p className="text-xl font-bold text-foreground">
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
            placeholder={t('rastreadorExt.searchChannelsPlaceholder', 'Buscar canais...')}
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
          {t('rastreadorExt.addChannel', 'Adicionar Canal')}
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
            <p className="text-sm text-foreground-subtle">{t('pages.rastreador.loadingChannels', 'Carregando canais...')}</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[900px]">
              <thead>
                <tr className="border-b border-border">
                  <th className="px-5 py-3 text-left text-[11px] font-semibold uppercase tracking-wider text-foreground-subtle">{t('rastreadorExt.channelCol', 'Canal')}</th>
                  <th className="px-5 py-3 text-left text-[11px] font-semibold uppercase tracking-wider text-foreground-subtle">{t('pages.rastreador.nicheCol', 'Nicho')}</th>
                  <th className="px-5 py-3 text-right text-[11px] font-semibold uppercase tracking-wider text-foreground-subtle">{t('rastreadorExt.subscribersCol', 'Inscritos')}</th>
                  <th className="px-5 py-3 text-right text-[11px] font-semibold uppercase tracking-wider text-foreground-subtle">{t('rastreadorExt.viewsCol', 'Views')}</th>
                  <th className="px-5 py-3 text-right text-[11px] font-semibold uppercase tracking-wider text-foreground-subtle">{t('rastreadorExt.videosCol', 'Vídeos')}</th>
                  <th className="px-5 py-3 text-right text-[11px] font-semibold uppercase tracking-wider text-foreground-subtle">{t('rastreadorExt.growth7d', 'Cresc. 7d')}</th>
                  <th className="px-5 py-3 text-right text-[11px] font-semibold uppercase tracking-wider text-foreground-subtle">{t('rastreadorExt.estimatedEarnings', 'Ganhos est.')}</th>
                  <th className="px-5 py-3 text-right text-[11px] font-semibold uppercase tracking-wider text-foreground-subtle">{t('rastreadorExt.vphBase', 'VPH base')}</th>
                  <th className="px-5 py-3 text-right text-[11px] font-semibold uppercase tracking-wider text-foreground-subtle">{t('rastreadorExt.actionsCol', 'Ações')}</th>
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
                            {t('rastreadorExt.viewStats', 'Ver estatísticas →')}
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
                        title={t('pages.rastreador.nicheTooltip', 'Nicho do canal (usado para CPM e análises)')}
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
                          ? t('rastreadorExt.growthCellFormat', '+{{views}} views / {{subs}} insc.').replace('{{views}}', formatViewCount(channel.views_gained_7d)).replace('{{subs}}', `${channel.subscribers_gained_7d >= 0 ? '+' : ''}${channel.subscribers_gained_7d}`)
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
                          aria-label={t('rastreadorExt.updateChannelData', 'Atualizar dados do canal')}
                          title={t('pages.rastreador.updateMetaTitle', 'Atualizar título, thumbnail e inscritos')}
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
                          aria-label={t('rastreadorExt.openOnYouTube', 'Abrir canal no YouTube')}
                        >
                          <ExternalLink className="size-4" />
                        </a>
                        <button
                          type="button"
                          onClick={() => handleRemove(channel.id)}
                          disabled={removingId === channel.id}
                          className="rounded-lg p-2 text-foreground-subtle transition-colors hover:bg-destructive/10 hover:text-destructive focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50"
                          aria-label={t('pages.rastreador.remove', 'Remover')}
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
                ? t('rastreadorExt.noChannelsTracked', 'Nenhum canal rastreado. Adicione um canal para começar.')
                : t('rastreadorExt.noChannelsSearch', 'Nenhum canal encontrado na busca.')}
            </p>
            {channels.length === 0 && (
              <button
                type="button"
                onClick={() => setModalOpen(true)}
                className="mt-2 flex items-center gap-2 rounded-lg bg-primary px-4 py-2.5 text-sm font-semibold text-primary-foreground"
              >
                <Plus className="size-4" />
                {t('rastreadorExt.addChannel', 'Adicionar Canal')}
              </button>
            )}
          </div>
        )}
      </div>

      {/* Delete Confirmation Dialog */}
      <Dialog
        open={deleteModalOpen}
        onOpenChange={setDeleteModalOpen}
        title={t('pages.rastreador.removeChannelTitle', 'Remover Canal')}
        description={t('rastreadorExt.removeConfirm', 'Tem certeza que deseja remover este canal?')}
        preventCloseOnLoading={true}
        loading={deleteLoading}
      >
        <DialogContent>
          <p className="text-sm text-foreground-subtle">
            {t('rastreadorExt.actionIrreversible', 'Esta ação não pode ser desfeita.')}
          </p>
        </DialogContent>
        
        <DialogFooter>
          <Button
            type="button"
            variant="outline"
            onClick={() => setDeleteModalOpen(false)}
            disabled={deleteLoading}
          >
            {t('common.cancel', 'Cancelar')}
          </Button>
          <Button
            type="button"
            className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
            onClick={confirmRemove}
            disabled={deleteLoading}
          >
            {deleteLoading ? (
              <>
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                {t('rastreadorExt.removing', 'Removendo...')}
              </>
            ) : (
              t('pages.rastreador.remove', 'Remover')
            )}
          </Button>
        </DialogFooter>
      </Dialog>
    </div>
  )
}
