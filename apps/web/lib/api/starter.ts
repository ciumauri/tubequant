'use client';

import { getApiBaseUrl } from './config';
import { getStoredToken } from './auth';
import { LaunchLimitError, type LaunchLimitExceededError } from './launch-limit-error';

// Types para o Starter AI
/** Nicho do Starter (segmento para planos/CPM). O campo category é agrupamento do nicho, não categoria YouTube. */
export interface Niche {
  id: number;
  name: string;
  /** Agrupamento do nicho (ex.: "Technology"). Não é categoria da API do YouTube. */
  category?: string;
  description?: string;
  created_at: string;
}

export interface Subniche {
  id: number;
  niche_id: number;
  name: string;
  description?: string;
  created_at: string;
}

export interface NicheScore {
  id: number;
  niche_id: number;
  score: number;
  competition_score: number;
  growth_score: number;
  monetization_score: number;
  outlier_rate: number;
  avg_vph: number;
  calculated_at: string;
}

export interface SubnicheScore {
  id: number;
  subniche_id: number;
  score: number;
  competition_score: number;
  growth_score: number;
  monetization_score: number;
  outlier_rate: number;
  avg_vph: number;
  calculated_at: string;
}

export interface ScrapedNicheItem {
  source: string;
  video_count: number;
  is_subniche?: boolean;
  // Removendo campos id e name pois API não retorna
}

export interface ScrapedSubnicheItem {
  source: string;
  parent_niche: string;
  video_count: number;
  id?: number; // Adicionar campo ID opcional
  name?: string; // Adicionar campo name opcional
}

export interface NicheWithScore {
  id: string | number; // API retorna number; compatível com string (source)
  name: string;
  category?: string;
  description?: string;
  created_at: string;
  score?: number;
  competition_score?: number;
  growth_score?: number;
  monetization_score?: number;
  outlier_rate?: number;
  avg_vph?: number;
  score_calculated_at?: string;
}

export interface SubnicheWithScore extends Subniche {
  score?: number;
  competition_score?: number;
  growth_score?: number;
  monetization_score?: number;
  outlier_rate?: number;
  avg_vph?: number;
  score_calculated_at?: string;
}

export interface VideoFormat {
  id: number;
  subniche_id?: number;
  niche_id?: number;
  name: string;
  hook_template?: string;
  structure_json?: Record<string, unknown>;
  recommended_duration_seconds?: number;
  thumbnail_rules?: Record<string, unknown>;
  cta_template?: string;
  created_at?: string;
}

export interface ContentPlan {
  id: string;
  user_id: string;
  niche_id: number;
  subniche_id?: number;
  period_days: number;
  plan_json: string;
  created_at: string;
}

export interface UserProgress {
  id: number;
  user_id: string;
  plan_id: string;
  step: string;
  status: 'pending' | 'completed' | 'skipped';
  updated_at: string;
}

export interface RecommendationRequest {
  goal?: 'income' | 'growth' | 'engagement';
  time_available?: 'low' | 'medium' | 'high';
  country?: string;
  language?: string;
  experience_level?: 'beginner' | 'intermediate' | 'advanced';
}

export interface RecommendationResponse {
  niches: NicheWithScore[];
  subniches: SubnicheWithScore[];
  total_results: number;
  filters_applied: Record<string, any>;
}

export interface ContentPlanStatusResponse {
  has_session: boolean;
  has_plan: boolean;
  session_id?: string;
  selected_niche?: string;
  selected_subniche?: string;
  last_plan_id?: string;
  niche_id?: number;
  subniche_id?: number;
  can_generate_content_plan?: boolean;
}

export interface ContentPlanGenerationRequest {
  niche_id: string; // Mudar para string para corresponder ao backend
  subniche_id?: number; // Manter como número
  period_days?: number;
  goal?: 'income' | 'growth' | 'engagement';
  time_available_hours?: number;
  format?: 'shorts' | 'long' | 'mixed'; // Corrigir para corresponder ao schema
  effort?: '15min' | '30min' | '1h'; // Corrigir para corresponder ao schema
  mode?: 'safe' | 'viral' | 'authority';
}

export interface DayVariationResponse {
  dayNumber: number;
  newTitle: string;
  newHook: string;
  newScript: string[];
  newCta: string;
}

export interface ContentPlanGenerationResponse {
  plan: ContentPlan;
  estimated_videos: number;
  difficulty_level: string;
  success_probability: number;
}

export interface ProgressUpdateRequest {
  step: string;
  status: 'pending' | 'completed' | 'skipped';
}

export interface ProgressUpdateResponse {
  progress: UserProgress;
  completion_rate: number;
  next_step?: string;
}

// API Client Functions
/** Lista nichos do Starter. category = filtro por agrupamento do nicho (não é categoria YouTube). */
export async function getNiches(params?: {
  limit?: number;
  offset?: number;
  /** Filtrar por agrupamento do nicho (ex.: "Technology"). */
  category?: string;
  min_score?: number;
  /** Ordenação: score, growth, monetization, competition, name */
  sort_by?: string;
  /** asc | desc */
  order?: string;
}): Promise<{ niches: NicheWithScore[]; total: number }> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');

  const searchParams = new URLSearchParams();

  if (params?.limit) searchParams.set('limit', params.limit.toString());
  if (params?.offset) searchParams.set('offset', params.offset.toString());
  if (params?.category) searchParams.set('category', params.category);
  if (params?.min_score) searchParams.set('min_score', params.min_score.toString());
  if (params?.sort_by) searchParams.set('sort_by', params.sort_by);
  if (params?.order) searchParams.set('order', params.order);

  const response = await fetch(`${getApiBaseUrl()}/api/starter/niches?${searchParams.toString()}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!response.ok) throw new Error('Failed to fetch niches');
  return response.json();
}

/** Match genérico: título + pilares + títulos vs todo o catálogo (API). */
export interface NicheMatchFromSignalsResponse {
  niche_id: number;
  niche_name: string;
  subniche_id?: number | null;
  subniche_name?: string | null;
  matched_by: 'niche' | 'subniche' | 'opportunity_fallback';
  lexical_score: number;
  confidence: number;
  refined_by_llm?: boolean;
}

export async function matchNicheFromSignals(body: {
  channel_title?: string;
  channel_description?: string;
  topic_categories?: string[];
  pillar_labels?: string[];
  sample_titles?: string[];
  sample_descriptions?: string[];
}): Promise<NicheMatchFromSignalsResponse> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const response = await fetch(`${getApiBaseUrl()}/api/starter/niches/match-from-signals`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
    body: JSON.stringify({
      channel_title: body.channel_title ?? '',
      channel_description: body.channel_description ?? '',
      topic_categories: body.topic_categories ?? [],
      pillar_labels: body.pillar_labels ?? [],
      sample_titles: body.sample_titles ?? [],
      sample_descriptions: body.sample_descriptions ?? [],
    }),
  });
  if (response.status === 400) {
    const err = await response.json().catch(() => ({}));
    throw new Error(typeof err.detail === 'string' ? err.detail : 'Não foi possível sugerir nicho');
  }
  if (!response.ok) throw new Error('Falha ao sugerir nicho');
  return response.json();
}

export async function getNicheById(id: number): Promise<NicheWithScore> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');

  const response = await fetch(`${getApiBaseUrl()}/api/starter/niches/${id}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!response.ok) throw new Error('Failed to fetch niche');
  return response.json();
}

export async function getSubnichesByNicheId(
  nicheId: number,
  params?: { limit?: number; offset?: number }
): Promise<{ subniches: SubnicheWithScore[]; total: number }> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');

  const searchParams = new URLSearchParams();

  if (params?.limit) searchParams.set('limit', params.limit.toString());
  if (params?.offset) searchParams.set('offset', params.offset.toString());

  const response = await fetch(
    `${getApiBaseUrl()}/api/starter/niches/${nicheId}/subniches?${searchParams.toString()}`,
    {
      headers: { Authorization: `Bearer ${token}` },
    }
  );
  if (!response.ok) throw new Error('Failed to fetch subniches');
  return response.json();
}

export async function getVideoFormatsBySubnicheId(
  subnicheId: number,
  params?: { limit?: number; offset?: number }
): Promise<{ formats: VideoFormat[]; total: number }> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');

  const searchParams = new URLSearchParams();

  if (params?.limit) searchParams.set('limit', params.limit.toString());
  if (params?.offset) searchParams.set('offset', params.offset.toString());

  const response = await fetch(
    `${getApiBaseUrl()}/api/starter/subniches/${subnicheId}/formats?${searchParams.toString()}`,
    {
      headers: { Authorization: `Bearer ${token}` },
    }
  );
  if (!response.ok) throw new Error('Failed to fetch video formats');
  return response.json();
}

export type NicheExampleChannelsResponse = {
  niche: string;
  example_channels: string[];
};

export async function getNicheExampleChannels(
  nicheName: string
): Promise<NicheExampleChannelsResponse> {
  const token = getStoredToken();
  if (!token) return { niche: nicheName, example_channels: [] };
  const searchParams = new URLSearchParams({ niche: nicheName });
  const response = await fetch(
    `${getApiBaseUrl()}/api/starter/niches/example-channels?${searchParams.toString()}`,
    { headers: { Authorization: `Bearer ${token}` } }
  );
  if (!response.ok) return { niche: nicheName, example_channels: [] };
  return response.json();
}

export type NicheRpmBenchmarkResponse = {
  niche: string;
  rpm_usd: number;
  category?: string;
};

export async function getNicheRpmBenchmark(
  nicheName: string
): Promise<NicheRpmBenchmarkResponse | null> {
  const token = getStoredToken();
  if (!token) return null;
  const searchParams = new URLSearchParams({ niche: nicheName });
  const response = await fetch(
    `${getApiBaseUrl()}/api/starter/niches/rpm-benchmark?${searchParams.toString()}`,
    { headers: { Authorization: `Bearer ${token}` } }
  );
  if (!response.ok) return null;
  const data = await response.json();
  return data.rpm_usd > 0 ? data : null;
}

/** Pacote de inteligência do nicho para o Wizard (RPM, canais, regras de otimização). Vindo do banco. */
export interface NicheIntelligenceResponse {
  niche_id: number;
  name: string;
  rpm_benchmark?: number | null;
  example_channels: Array<{ name?: string; url: string }>;
  optimization_rules?: Record<string, string[] | unknown> | null;
}

export async function getNicheIntelligence(nicheId: number): Promise<NicheIntelligenceResponse> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const response = await fetch(`${getApiBaseUrl()}/api/starter/niche-intelligence/${nicheId}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!response.ok) throw new Error('Failed to fetch niche intelligence');
  return response.json();
}

/** Inteligência do subnicho (RPM, canais) — use quando o usuário escolheu um subnicho no passo 5. */
export async function getSubnicheIntelligence(
  subnicheId: number
): Promise<NicheIntelligenceResponse> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const response = await fetch(
    `${getApiBaseUrl()}/api/starter/subniche-intelligence/${subnicheId}`,
    {
      headers: { Authorization: `Bearer ${token}` },
    }
  );
  if (!response.ok) throw new Error('Failed to fetch subniche intelligence');
  return response.json();
}

/** Roadmap de 21 dias (Meu Lançamento - onboarding ativo) */
export interface LaunchRoadmapTask {
  task_id: string;
  day_number: number;
  title: string;
  label?: string;
  description?: string;
  status: string;
  action_type?: string;
  action_label?: string;
  action_url?: string;
  action_route?: string;
  locked: boolean;
}

export interface LaunchRoadmapPhase {
  phase_id: string;
  title: string;
  days_range: string;
  tasks: LaunchRoadmapTask[];
}

export interface LaunchRoadmapResponse {
  phases: LaunchRoadmapPhase[];
  can_generate_content_plan: boolean;
  /** Plano vinculado ao roadmap (Dias 9-18 exibem os vídeos deste plano) */
  content_plan_id?: string | null;
  /** ID do lançamento ativo (para edição) */
  launch_id?: string | null;
  /** Nome do lançamento ativo */
  launch_name?: string | null;
  /** Mercado alvo: BR (PT-BR) | GLOBAL (EN-US) */
  target_market?: string;
  /** Idioma dos roteiros gerados */
  script_locale?: string;
  /** Seeds alto CPM quando target_market=GLOBAL (ex: finance, SaaS, biohacking) */
  suggested_global_seed_keywords?: string[];
  /** Canais (YouTube IDs) para otimização deste lançamento; vazio = todos os rastreados (global) */
  optimizer_channel_ids?: string[];
}

export interface LaunchRoadmapUpdateRequest {
  task_id: string;
  status: 'pending' | 'completed' | 'skipped';
}

export async function getLaunchRoadmap(): Promise<LaunchRoadmapResponse> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const response = await fetch(`${getApiBaseUrl()}/api/starter/launch-roadmap`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!response.ok) throw new Error('Failed to fetch launch roadmap');
  return response.json();
}

export async function updateLaunchRoadmapTask(body: LaunchRoadmapUpdateRequest): Promise<void> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const response = await fetch(`${getApiBaseUrl()}/api/starter/launch-roadmap`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    const errBody = await response.json().catch(() => ({}));
    const detail =
      typeof (errBody as { detail?: string }).detail === 'string'
        ? (errBody as { detail: string }).detail
        : undefined;
    throw new Error(detail || `Falha ao atualizar (${response.status})`);
  }
}

/** Checklist de configuração do canal (cada item pode ter subitens). */
export interface ChannelConfigChecklistSubItem {
  id: string;
  title: string;
  task_id: string;
  status: string;
}

export interface ChannelConfigChecklistItem {
  item_id: string;
  title: string;
  task_id: string | null;
  status: string | null;
  sub_items: ChannelConfigChecklistSubItem[];
}

export interface ChannelConfigChecklistResponse {
  items: ChannelConfigChecklistItem[];
}

export async function getChannelConfigChecklist(): Promise<ChannelConfigChecklistResponse> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const response = await fetch(`${getApiBaseUrl()}/api/starter/channel-config-checklist`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!response.ok) throw new Error('Failed to fetch channel config checklist');
  return response.json();
}

/** Salva apenas a escolha de nicho/subnicho (sem gerar plano). Usado ao ir para Meu Lançamento. */
export async function saveLaunchStateNiche(nicheId: number, subnicheId?: number): Promise<void> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const response = await fetch(`${getApiBaseUrl()}/api/starter/launch-state`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
    body: JSON.stringify({ niche_id: nicheId, subniche_id: subnicheId ?? null }),
  });
  if (!response.ok) throw new Error('Falha ao salvar nicho');
}

/** Reseta nicho e plano de conteúdo. Permite recomeçar ou criar novo lançamento. */
export async function resetLaunchState(): Promise<void> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const response = await fetch(`${getApiBaseUrl()}/api/starter/launch-state/reset`, {
    method: 'POST',
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!response.ok) throw new Error('Falha ao resetar lançamento');
}

/** Lançamento na lista de Meus lançamentos */
export interface LaunchListItem {
  id: string;
  name: string;
  niche_id?: number | null;
  niche_name?: string | null;
  subniche_id?: number | null;
  subniche_name?: string | null;
  /** Plano vinculado (Dias 9-18, Kit Viral) */
  content_plan_id?: string | null;
  /** BR | GLOBAL — tendências/mercado; independente do idioma do roteiro */
  target_market?: string;
  /** Idioma dos roteiros gerados (BCP-47), ex.: pt-BR, pt-PT, en-US, es-ES */
  script_locale?: string;
  /** Seeds alto CPM quando target_market=GLOBAL */
  suggested_global_seed_keywords?: string[];
  created_at: string;
  is_active: boolean;
  is_archived: boolean;
  status: 'not_started' | 'in_progress' | 'completed';
  progress_percentage: number;
}

export interface LaunchesListResponse {
  launches: LaunchListItem[];
  active_launch_id: string | null;
  plan_limit: number;
  active_count: number;
}

export type { LaunchLimitExceededError } from './launch-limit-error';
export { LaunchLimitError } from './launch-limit-error';

/** Lista todos os lançamentos do usuário */
export async function listLaunches(): Promise<LaunchesListResponse> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const response = await fetch(`${getApiBaseUrl()}/api/starter/launches`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!response.ok) throw new Error('Falha ao listar lançamentos');
  return response.json();
}

/** Cria um novo lançamento e define como ativo.
 *  Lança LaunchLimitError (HTTP 402) se o limite de slots do plano for atingido.
 *  Aceita nome (string) ou objeto { name?, target_market?, script_locale? }. */
export async function createLaunch(
  nameOrParams?:
    | string
    | {
        name?: string;
        target_market?: 'BR' | 'GLOBAL';
        script_locale?: 'pt-BR' | 'pt-PT' | 'en-US' | 'en-GB' | 'es-ES' | 'es-MX' | 'es';
        optimizer_channel_ids?: string[];
      }
): Promise<LaunchListItem> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const params = typeof nameOrParams === 'string' ? { name: nameOrParams } : nameOrParams;
  const body: Record<string, unknown> = { name: params?.name || 'Meu lançamento' };
  if (params?.target_market) body.target_market = params.target_market;
  if (params?.script_locale) body.script_locale = params.script_locale;
  if (params?.optimizer_channel_ids) body.optimizer_channel_ids = params.optimizer_channel_ids;
  const response = await fetch(`${getApiBaseUrl()}/api/starter/launches`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
    body: JSON.stringify(body),
  });
  if (response.status === 402) {
    const body = await response.json();
    throw new LaunchLimitError(body.detail as LaunchLimitExceededError);
  }
  if (!response.ok) throw new Error('Falha ao criar lançamento');
  return response.json();
}

/** Cria lançamento completo a partir de canal (server-side). */
export async function bootstrapLaunchFromChannel(params: {
  channel_url_or_id: string;
  name?: string;
  target_market?: 'BR' | 'GLOBAL';
}): Promise<LaunchListItem> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const response = await fetch(`${getApiBaseUrl()}/api/starter/launches/bootstrap-from-channel`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
    body: JSON.stringify({
      channel_url_or_id: params.channel_url_or_id,
      name: params.name ?? undefined,
      target_market: params.target_market ?? 'BR',
    }),
  });
  if (response.status === 402) {
    const body = await response.json();
    throw new LaunchLimitError(body.detail as LaunchLimitExceededError);
  }
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error(typeof (err as any).detail === 'string' ? (err as any).detail : 'Falha ao criar lançamento');
  }
  return response.json();
}

/** Arquiva um lançamento, liberando o slot do plano. */
export async function archiveLaunch(launchId: string): Promise<LaunchListItem> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const response = await fetch(`${getApiBaseUrl()}/api/starter/launches/${launchId}/archive`, {
    method: 'PATCH',
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!response.ok) throw new Error('Falha ao arquivar lançamento');
  return response.json();
}

/** Deleta um lançamento permanentemente (irreversível). */
export async function deleteLaunch(launchId: string): Promise<{ ok: true; deleted_launch_id: string }> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const response = await fetch(`${getApiBaseUrl()}/api/starter/launches/${launchId}`, {
    method: 'DELETE',
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error(typeof err.detail === 'string' ? err.detail : 'Falha ao deletar lançamento');
  }
  return response.json();
}

/** Desarquiva um lançamento (somente Pro). */
export async function unarchiveLaunch(launchId: string): Promise<LaunchListItem> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const response = await fetch(`${getApiBaseUrl()}/api/starter/launches/${launchId}/unarchive`, {
    method: 'PATCH',
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    // Mantém compat: 402 pode ser limite de slots ou pro required
    if (response.status === 402) {
      const detail = (err as { detail?: any }).detail;
      // Se tiver shape do limite, reaproveita LaunchLimitError
      if (detail && typeof detail === 'object' && detail.error_code === 'LAUNCH_LIMIT_EXCEEDED') {
        throw new LaunchLimitError(detail as LaunchLimitExceededError);
      }
      const msg = detail?.message || 'Desarquivar disponível apenas no plano Pro.'
      throw new Error(msg);
    }
    throw new Error(typeof err.detail === 'string' ? err.detail : 'Falha ao desarquivar lançamento');
  }
  return response.json();
}

/** Define o lançamento ativo do usuário */
export async function setActiveLaunch(launchId: string): Promise<void> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const response = await fetch(`${getApiBaseUrl()}/api/starter/launches/${launchId}/active`, {
    method: 'PATCH',
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!response.ok) throw new Error('Falha ao definir lançamento ativo');
}

/** Alterna favorito de vídeo outlier (Dia 1 validação). */
export interface KeywordFavoriteItem {
  keyword: string;
  volume_score: number | null;
  trend: string | null;
  frequency?: number | null;
  trends_score?: number | null;
}

export async function getKeywordFavorites(launchId: string): Promise<KeywordFavoriteItem[]> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const response = await fetch(
    `${getApiBaseUrl()}/api/starter/launches/${launchId}/keyword-favorites`,
    {
      headers: { Authorization: `Bearer ${token}` },
    }
  );
  if (!response.ok) throw new Error('Falha ao carregar favoritos');
  const data = await response.json();
  return data.keywords;
}

export async function toggleKeywordFavorite(
  launchId: string,
  keyword: string,
  volumeScore?: number | null,
  trend?: string | null,
  frequency?: number | null,
  trendsScore?: number | null
): Promise<{ is_favorited: boolean }> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const response = await fetch(
    `${getApiBaseUrl()}/api/starter/launches/${launchId}/keyword-favorites`,
    {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
      body: JSON.stringify({
        keyword,
        volume_score: volumeScore ?? null,
        trend: trend ?? null,
        frequency: frequency ?? null,
        trends_score: trendsScore ?? null,
      }),
    }
  );
  if (!response.ok) throw new Error('Falha ao favoritar keyword');
  return response.json();
}

export interface OutlierFavoriteItem {
  video_id: string;
  title: string | null;
  /** Tradução do título (ex: EN → PT-BR para exibição) */
  title_translated?: string | null;
  thumbnail_url: string | null;
  channel_title: string | null;
  view_count_text: string | null;
  published_time_text: string | null;
}

export async function getOutlierFavorites(launchId: string): Promise<OutlierFavoriteItem[]> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const response = await fetch(
    `${getApiBaseUrl()}/api/starter/launches/${launchId}/outlier-favorites`,
    {
      headers: { Authorization: `Bearer ${token}` },
    }
  );
  if (!response.ok) throw new Error('Falha ao carregar favoritos');
  const data = await response.json();
  return (data.videos ?? []) as OutlierFavoriteItem[];
}

export async function toggleOutlierFavorite(
  launchId: string,
  videoId: string,
  meta?: {
    title?: string | null;
    title_translated?: string | null;
    thumbnail_url?: string | null;
    channel_title?: string | null;
    view_count_text?: string | null;
    published_time_text?: string | null;
  }
): Promise<{ is_favorited: boolean }> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const response = await fetch(
    `${getApiBaseUrl()}/api/starter/launches/${launchId}/outlier-favorites/${videoId}`,
    {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
      body: JSON.stringify(meta ?? {}),
    }
  );
  if (!response.ok) throw new Error('Falha ao favoritar vídeo');
  return response.json();
}

/** Progresso da validação Dia 1. */
export interface ValidationProgress {
  alert_viewed: boolean;
  searches_count: number;
  favorites_count: number;
}

export async function getValidationProgress(launchId: string): Promise<ValidationProgress> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const response = await fetch(
    `${getApiBaseUrl()}/api/starter/launches/${launchId}/validation-progress`,
    {
      headers: { Authorization: `Bearer ${token}` },
    }
  );
  if (!response.ok) throw new Error('Falha ao carregar progresso');
  return response.json();
}

export async function markAlertViewed(launchId: string): Promise<void> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const response = await fetch(
    `${getApiBaseUrl()}/api/starter/launches/${launchId}/validation-progress/alert-viewed`,
    {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}` },
    }
  );
  if (!response.ok) throw new Error('Falha ao marcar alerta');
}

export async function incrementValidationSearch(
  launchId: string
): Promise<{ searches_count: number }> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const response = await fetch(
    `${getApiBaseUrl()}/api/starter/launches/${launchId}/validation-progress/increment-search`,
    {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}` },
    }
  );
  if (!response.ok) throw new Error('Falha ao registrar busca');
  return response.json();
}

/** Atualiza dados do lançamento (nome, nicho, subnicho, mercado alvo, canais do otimizador) */
export async function updateLaunch(
  launchId: string,
  data: {
    name?: string;
    niche_id?: number;
    subniche_id?: number;
    target_market?: 'BR' | 'GLOBAL';
    script_locale?: 'pt-BR' | 'pt-PT' | 'en-US' | 'en-GB' | 'es-ES' | 'es-MX' | 'es';
    optimizer_channel_ids?: string[];
  }
): Promise<LaunchListItem> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const body: Record<string, unknown> = {};
  if (data.name !== undefined) body.name = data.name;
  if (data.niche_id !== undefined) body.niche_id = data.niche_id;
  if (data.subniche_id !== undefined) body.subniche_id = data.subniche_id;
  if (data.target_market !== undefined) body.target_market = data.target_market;
  if (data.script_locale !== undefined) body.script_locale = data.script_locale;
  if (data.optimizer_channel_ids !== undefined)
    body.optimizer_channel_ids = data.optimizer_channel_ids;
  const response = await fetch(`${getApiBaseUrl()}/api/starter/launches/${launchId}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
    body: JSON.stringify(body),
  });
  if (!response.ok) throw new Error('Falha ao atualizar lançamento');
  return response.json();
}

export async function getScrapedNiches(): Promise<ScrapedNicheItem[]> {
  const token = getStoredToken();

  const response = await fetch(`${getApiBaseUrl()}/api/dashboard/scraped-videos/niches`, {
    headers: {}, // Removido temporariamente para testar
  });
  if (!response.ok) throw new Error('Failed to fetch scraped niches');
  const data = await response.json();
  console.log('Resposta da API niches:', data);
  return data;
}

export async function getScrapedSubniches(
  nicheId?: number
): Promise<{ subniches: ScrapedSubnicheItem[]; total: number }> {
  const token = getStoredToken();

  const response = await fetch(`${getApiBaseUrl()}/api/dashboard/scraped-videos/subniches`, {
    headers: {}, // Removido temporariamente para testar
  });
  if (!response.ok) throw new Error('Failed to fetch scraped subniches');
  const data = await response.json();
  console.log('Resposta da API subniches:', data);

  // A API retorna array direto, precisamos transformar no formato esperado
  return {
    subniches: data,
    total: data.length,
  };
}

export async function getRecommendations(
  request: RecommendationRequest
): Promise<RecommendationResponse> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');

  const searchParams = new URLSearchParams();

  // Mapear valores do frontend para o backend
  const goalMap = {
    income: 'income',
    growth: 'business',
    engagement: 'personal',
  };

  if (request.goal) {
    const mappedGoal = goalMap[request.goal] || 'income';
    searchParams.set('goal', mappedGoal);
  }
  if (request.time_available) {
    const timeMap = {
      low: 5,
      medium: 15,
      high: 30,
    };
    searchParams.set('time_available_hours', (timeMap[request.time_available] || 15).toString());
  }
  if (request.country) searchParams.set('country', request.country);
  if (request.language) searchParams.set('language', request.language);
  if (request.experience_level) {
    const expMap = {
      beginner: 'beginner',
      intermediate: 'intermediate',
      advanced: 'advanced',
    };
    searchParams.set('experience_level', expMap[request.experience_level] || 'beginner');
  }

  const response = await fetch(
    `${getApiBaseUrl()}/api/starter/recommendations?${searchParams.toString()}`,
    {
      headers: { Authorization: `Bearer ${token}` },
    }
  );
  if (!response.ok) throw new Error('Failed to get recommendations');
  return response.json();
}

export async function generateContentPlan(
  request: ContentPlanGenerationRequest
): Promise<ContentPlanGenerationResponse> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');

  const body: Record<string, unknown> = {
    niche_id: request.niche_id,
    subniche_id: request.subniche_id ?? undefined,
    period_days: request.period_days ?? 21,
    goal: request.goal ?? undefined,
    time_available_hours: request.time_available_hours ?? undefined,
    format: request.format ?? 'shorts',
    effort: request.effort ?? '30min',
    mode: request.mode ?? 'viral',
  };
  const response = await fetch(`${getApiBaseUrl()}/api/starter/content-plan`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(body),
  });
  if (!response.ok) throw new Error('Failed to generate content plan');
  return response.json();
}

export async function getContentPlanStatus(): Promise<ContentPlanStatusResponse> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const response = await fetch(`${getApiBaseUrl()}/api/starter/content-plan/status`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!response.ok) throw new Error('Failed to fetch content plan status');
  return response.json();
}

export async function getContentPlans(params?: {
  limit?: number;
}): Promise<{ plans: ContentPlan[]; total: number }> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const searchParams = new URLSearchParams();
  if (params?.limit) searchParams.set('limit', params.limit.toString());
  const response = await fetch(
    `${getApiBaseUrl()}/api/starter/content-plan?${searchParams.toString()}`,
    {
      headers: { Authorization: `Bearer ${token}` },
    }
  );
  if (!response.ok) throw new Error('Failed to fetch content plans');
  return response.json();
}

export async function getContentPlanById(id: string): Promise<ContentPlan> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const response = await fetch(`${getApiBaseUrl()}/api/starter/content-plan/${id}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!response.ok) throw new Error('Failed to fetch content plan');
  return response.json();
}

/** Cria draft de kit no banco (Gerador → Central do Kit). Retorna draft_id para ?draft_id=xxx */
export async function createKitDraft(body: {
  script: string;
  formatted_script?: string;
  narration_ready_text?: string;
  niche?: string;
  subniche?: string;
  language?: string;
  topic?: string;
}): Promise<{ draft_id: string }> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const response = await fetch(`${getApiBaseUrl()}/api/starter/kit-drafts`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
    body: JSON.stringify(body),
  });
  if (!response.ok) throw new Error('Falha ao criar draft do kit');
  return response.json();
}

export async function updateContentPlanProgress(
  planId: string,
  request: ProgressUpdateRequest
): Promise<ProgressUpdateResponse> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const response = await fetch(`${getApiBaseUrl()}/api/starter/content-plan/${planId}/progress`, {
    method: 'PATCH',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(request),
  });
  if (!response.ok) throw new Error('Failed to update progress');
  return response.json();
}

export async function getContentPlanProgress(planId: string): Promise<{
  progress: UserProgress[];
  completion_rate: number;
  total_steps?: number;
  completed_steps?: number;
  pending_steps?: number;
  skipped_steps?: number;
}> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const response = await fetch(`${getApiBaseUrl()}/api/starter/content-plan/${planId}/progress`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!response.ok) throw new Error('Failed to fetch progress');
  return response.json();
}

export async function deleteContentPlan(planId: string): Promise<void> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const response = await fetch(`${getApiBaseUrl()}/api/starter/content-plan/${planId}`, {
    method: 'DELETE',
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!response.ok) throw new Error('Falha ao excluir plano');
}

export async function generateDayVariation(
  planId: string,
  dayNumber: number
): Promise<DayVariationResponse> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const response = await fetch(
    `${getApiBaseUrl()}/api/starter/content-plan/${planId}/days/${dayNumber}/variation`,
    { method: 'POST', headers: { Authorization: `Bearer ${token}` } }
  );
  if (!response.ok) throw new Error('Falha ao gerar variação');
  return response.json();
}

/** Meu Lançamento: atualiza ideias e/ou vídeos de um dia (9-18). */
export async function updatePlanDay(
  planId: string,
  dayNumber: number,
  body: { ideas?: Array<Record<string, unknown>>; videos?: Array<Record<string, unknown>> }
): Promise<{ day: number; ideas: unknown[]; videos: unknown[] }> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const response = await fetch(
    `${getApiBaseUrl()}/api/starter/content-plan/${planId}/days/${dayNumber}`,
    {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
      body: JSON.stringify(body),
    }
  );
  if (!response.ok) throw new Error('Falha ao atualizar dia do plano');
  return response.json();
}

export interface GenerateDayModelingContext {
  reference_video_id?: string;
  reference_video_title?: string;
  hook_style?: import('@/lib/hook-templates').HookStyle;
  video_index?: number;
  /** UUID de uma config BYOK: tentar primeiro ao gerar roteiros (ignorado se use_platform_runpod). */
  llm_config_id?: string;
  /** RunPod da plataforma (Pro/Enterprise + chave no Admin). */
  use_platform_runpod?: boolean;
  /**
   * Se true, a API responde HTTP 422 com corpo `detail` = RetentionValidationResult quando o roteiro
   * não passa na validação contra os beats PicoClaw (evita TTS com roteiro “estourado”).
   */
  strict_retention?: boolean;
}

/** Corpo de generate-ideas: referência + gancho. */
export type GenerateDayIdeasModeling = Pick<
  GenerateDayModelingContext,
  'reference_video_id' | 'reference_video_title' | 'hook_style'
>;

/** Meu Lançamento: gera 3 ideias para o dia (9-18) via IA e salva no plano. */
export async function generatePlanDayIdeas(
  planId: string,
  dayNumber: number,
  modeling?: GenerateDayIdeasModeling
): Promise<{ ideas: Array<Record<string, unknown>>; metadata: Record<string, unknown> }> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  // Sempre enviar JSON válido: Content-Type application/json + body vazio quebra o parse no FastAPI
  const response = await fetch(
    `${getApiBaseUrl()}/api/starter/content-plan/${planId}/days/${dayNumber}/generate-ideas`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
      body: JSON.stringify(modeling ?? {}),
    }
  );
  if (!response.ok) throw new Error('Falha ao gerar ideias do dia');
  return response.json();
}

/** Meu Lançamento: gera 3 roteiros para o dia (9-18) a partir das 3 ideias via IA. */
export async function generatePlanDayScripts(
  planId: string,
  dayNumber: number,
  modeling?: GenerateDayModelingContext,
  videoIndex?: number
): Promise<{
  videos: Array<{
    title?: string;
    hook?: string;
    script?: string;
    reference_video_title?: string;
    hook_style?: string;
    modeled?: boolean;
  }>;
}> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const payload: Record<string, unknown> = { ...(modeling ?? {}) }
  if (videoIndex != null) payload.video_index = videoIndex
  const response = await fetch(
    `${getApiBaseUrl()}/api/starter/content-plan/${planId}/days/${dayNumber}/generate-scripts`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
      body: JSON.stringify(payload),
    }
  );
  if (!response.ok) {
    const msg = (await response.json().catch(() => ({}))) as { detail?: unknown };
    const d = msg.detail;
    if (response.status === 422 && isRetentionValidationResultPayload(d)) {
      throw new RetentionValidationError(d);
    }
    const message =
      typeof d === 'string'
        ? d
        : d != null && typeof d === 'object'
          ? JSON.stringify(d)
          : 'Falha ao gerar roteiros do dia';
    throw new Error(message);
  }
  return response.json();
}

export interface ScriptEngineByokOption {
  id: string;
  label: string;
  provider: string;
  model: string;
  /** Nome amigável do provedor (ex.: Google Gemini, Groq). */
  display_name?: string;
}

export interface ScriptEngineOptionsResponse {
  byok_configs: ScriptEngineByokOption[];
  platform_runpod_available: boolean;
}

/** Linha de resposta de GET /api/llm/configs (subset usado no fallback). */
export type LlmConfigRowForScriptSelect = {
  id: string;
  provider: string;
  display_name: string;
  model: string;
  config_name?: string | null;
  is_enabled?: boolean | number | string;
  sort_order?: number;
};

/** Alinhado ao backend `_coerce_custom_settings_enabled`: só exclui desligado explícito. */
export function isLlmConfigRowActiveForScript(c: LlmConfigRowForScriptSelect): boolean {
  const v = c.is_enabled;
  if (v === false || v === 0) return false;
  if (v === true || v === 1) return true;
  if (typeof v === 'string') {
    const s = v.trim().toLowerCase();
    if (s === 'false' || s === '0' || s === 'no' || s === 'off') return false;
  }
  return true;
}

function scriptEngineBaseLabelFromConfig(c: LlmConfigRowForScriptSelect): string {
  const display = (c.display_name || c.provider || 'BYOK').trim();
  const cn = (c.config_name || '').trim();
  const model = (c.model || '').trim();
  if (cn) return `${display} — ${cn}`;
  if (model) return `${display} — ${model}`;
  return display;
}

/** Monta as mesmas opções do endpoint script-engine-options a partir de GET /configs (fallback). */
export function buildScriptEngineOptionsFromConfigs(
  configs: LlmConfigRowForScriptSelect[]
): ScriptEngineByokOption[] {
  const active = configs.filter((c) => isLlmConfigRowActiveForScript(c));
  active.sort((a, b) => {
    const da = (a.display_name || a.provider || '').toLowerCase();
    const db = (b.display_name || b.provider || '').toLowerCase();
    if (da !== db) return da.localeCompare(db);
    const ao = a.sort_order ?? 0;
    const bo = b.sort_order ?? 0;
    if (ao !== bo) return ao - bo;
    return String(a.id).localeCompare(String(b.id));
  });
  const tally: Record<string, number> = {};
  for (const c of active) {
    const b = scriptEngineBaseLabelFromConfig(c);
    tally[b] = (tally[b] ?? 0) + 1;
  }
  const seen: Record<string, number> = {};
  return active.map((c) => {
    const base = scriptEngineBaseLabelFromConfig(c);
    seen[base] = (seen[base] ?? 0) + 1;
    const n = seen[base];
    const label = (tally[base] ?? 0) > 1 ? `${base} · ${n}` : base;
    return {
      id: c.id,
      label,
      provider: c.provider,
      model: c.model,
      display_name: (c.display_name || c.provider || '').trim(),
    };
  });
}

/** Opções de IA para geração de roteiro (BYOK + RunPod plataforma). */
export async function getScriptEngineOptions(): Promise<ScriptEngineOptionsResponse> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const base = getApiBaseUrl();
  const headers = { Authorization: `Bearer ${token}` };
  const response = await fetch(`${base}/api/llm/script-engine-options`, { headers });
  if (response.ok) return response.json();
  const res2 = await fetch(`${base}/api/llm/configs`, { headers });
  if (!res2.ok) {
    let detail = 'Falha ao carregar opções de IA para roteiro';
    try {
      const msg = (await res2.json()) as { detail?: string };
      if (typeof msg.detail === 'string') detail = msg.detail;
    } catch {
      /* ignore */
    }
    throw new Error(detail);
  }
  const configs = (await res2.json()) as LlmConfigRowForScriptSelect[];
  return {
    byok_configs: buildScriptEngineOptionsFromConfigs(configs),
    platform_runpod_available: false,
  };
}

/** Resultado da validação PicoClaw × roteiro (metadata da API; opcional). */
export interface RetentionValidationSegmentItem {
  beat_index: number;
  timestamp?: string | null;
  text?: string;
  target_duration_sec?: number | null;
  target_words?: number | null;
  actual_words?: number;
  delta_ratio?: number | null;
  estimated_speech_sec?: number | null;
  status: string;
  code?: string | null;
}

export interface RetentionValidationResult {
  is_valid: boolean;
  skipped?: boolean;
  reason?: string | null;
  error_codes?: string[];
  failed_beat_indices?: number[];
  segments?: RetentionValidationSegmentItem[];
  error_report?: string;
  language?: string;
  wps_used?: number | null;
  overflow_tolerance?: number | null;
  underflow_warning_ratio?: number | null;
  parsed_segment_count?: number | null;
  beat_count?: number | null;
  detail?: string | null;
}

/** Identifica o payload `detail` do HTTP 422 emitido por `strict_retention` no backend. */
export function isRetentionValidationResultPayload(d: unknown): d is RetentionValidationResult {
  if (d === null || typeof d !== 'object') return false;
  const o = d as Record<string, unknown>;
  if (typeof o.is_valid !== 'boolean') return false;
  return (
    Array.isArray(o.error_codes) ||
    typeof o.skipped === 'boolean' ||
    Array.isArray(o.segments) ||
    typeof o.parsed_segment_count === 'number' ||
    Array.isArray(o.failed_beat_indices)
  );
}

/**
 * Erro HTTP 422 da validação determinística de retenção (PicoClaw × roteiro).
 * O cliente pode inspecionar `details` sem `JSON.parse` manual.
 */
export class RetentionValidationError extends Error {
  readonly status = 422 as const;
  readonly details: RetentionValidationResult;

  constructor(details: RetentionValidationResult, message?: string) {
    const msg =
      message?.trim() ||
      details.error_report?.trim() ||
      (details.error_codes?.length ? details.error_codes.join(', ') : '') ||
      'Validação de retenção falhou.';
    super(msg);
    this.name = 'RetentionValidationError';
    this.details = details;
    Object.setPrototypeOf(this, RetentionValidationError.prototype);
  }
}

// Types para geração de conteúdo com LLM
export interface ScriptGenerationRequest {
  niche: string;
  subniche: string;
  duration_minutes: number;
  style: string;
  language?: string;
  topic?: string;
  idea_description?: string;
  llm_config_id?: string;
  use_platform_runpod?: boolean;
  provider?: string;
  model?: string;
  max_tokens?: number;
  temperature?: number;
  // Modelagem de sucesso
  reference_video_title?: string;
  reference_video_id?: string;
  hook_style?: import('@/lib/hook-templates').HookStyle;
  /** default = Copywriter de Retenção; hardcore = gancho ultra-curto, zero enrolação */
  retention_level?: 'default' | 'hardcore';
  /** Legado: ignorado pela API atual (geração em uma chamada). */
  expert_pipeline_state?: Record<string, unknown>;
  /**
   * Reservado para quando o mesmo pedido incluir beats PicoClaw; com pipeline unificado,
   * `true` pode forçar HTTP 422 se a validação de retenção falhar.
   */
  strict_retention?: boolean;
}

export interface ScriptGenerationResponse {
  script: string;
  /** Roteiro com marcadores [GANCHO], [CONTEÚDO] etc. (igual a script). */
  formatted_script?: string;
  /** Texto limpo para colar no ElevenLabs/Play.ht (sem etiquetas). */
  narration_ready_text?: string;
  metadata: {
    niche: string;
    subniche: string;
    duration_minutes: number;
    style: string;
    provider: string;
    model: string;
    tokens_used: number;
    cost_usd: string;
    reference_video_title?: string;
    hook_style?: string;
    modeled?: boolean;
    retention_level?: string;
    language?: string;
    word_count?: number;
    word_limit?: number;
    exceeded_limit?: boolean;
    /** `single_call` = uma chamada LLM; `expert` apenas em dados antigos. */
    script_pipeline?: 'single_call' | 'expert';
    expert?: Record<string, unknown>;
    /** Presente no pipeline Meu Lançamento com vídeo de referência / beats PicoClaw. */
    retention_validation?: RetentionValidationResult;
  };
}

export interface TitleGenerationRequest {
  topic: string;
  niche: string;
  subniche?: string;
  target_audience?: string;
  keywords?: string[];
  count?: number;
  language?: string;
  provider?: string;
  model?: string;
  max_tokens?: number;
  temperature?: number;
  // Modelagem de sucesso
  reference_video_title?: string;
  hook_style?: import('@/lib/hook-templates').HookStyle;
}

export interface CTRAdvisorRequest {
  title: string;
  niche: string;
  subniche?: string;
  hook_style?: import('@/lib/hook-templates').HookStyle;
  reference_video_title?: string;
  provider?: string;
  model?: string;
}

export interface CTRAdvisorResponse {
  score: number;
  clarity: number;
  curiosity: number;
  emotion: number;
  improved_title: string;
  thumbnail_concept: string;
  /** Frase curta (3-4 palavras) para overlay; gatilho de curiosidade. */
  thumbnail_text: string;
  /** 3 opções de frase curta para o usuário escolher. */
  short_thumb_options?: string[];
  feedback: string;
}

/** Motor F: cena do guia visual (timestamp, narração literal, descrição PT, prompt EN). */
export interface VisualSceneItem {
  timestamp_estimated: string;
  /** Trecho literal do roteiro (o que a voz fala). */
  audio_segment: string;
  /** Nota em português: o que mostrar na cena (plano / foco). */
  scene_description_pt?: string;
  /** Prompt EN para geração de imagem (IA). */
  scene_prompt_en: string;
  /**
   * Busca EN para stock de vídeo (Pexels/Pixabay): curta, palavras-chave — não é o mesmo texto que scene_prompt_en.
   */
  stock_video_query?: string;
  /** Prompt EN para geração de vídeo por IA (text-to-video: movimento, câmera, ação no tempo). */
  video_prompt_en?: string;
}

export interface VisualScriptResponse {
  scenes: VisualSceneItem[];
}

export interface TitleGenerationResponse {
  titles: string[];
  metadata: {
    topic: string;
    niche: string;
    subniche?: string;
    count_requested: number;
    provider: string;
    model: string;
    tokens_used: number;
    cost_usd: string;
  };
}

export interface IdeaGenerationRequest {
  niche: string;
  subniche: string;
  content_type: string;
  target_audience?: string;
  count?: number;
  language?: string;
  provider?: string;
  model?: string;
  max_tokens?: number;
  temperature?: number;
}

export interface IdeaGenerationResponse {
  ideas: Array<{
    title: string;
    description: string;
    viral_potential: number;
    estimated_views: string;
    difficulty: 'easy' | 'medium' | 'hard';
  }>;
  metadata: {
    niche: string;
    subniche: string;
    content_type: string;
    count_requested: number;
    provider: string;
    model: string;
    tokens_used: number;
    cost_usd: string;
  };
}

// API Functions para geração de conteúdo com LLM
export async function generateVideoScript(
  request: ScriptGenerationRequest
): Promise<ScriptGenerationResponse> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');

  const response = await fetch(`${getApiBaseUrl()}/api/llm/generate-script`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(request),
  });
  if (!response.ok) throw new Error('Falha ao gerar script');
  return response.json();
}

export async function generateVideoTitles(
  request: TitleGenerationRequest
): Promise<TitleGenerationResponse> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');

  const response = await fetch(`${getApiBaseUrl()}/api/llm/generate-titles`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(request),
  });
  if (!response.ok) throw new Error('Falha ao gerar títulos');
  return response.json();
}

export async function generateVideoIdeas(
  request: IdeaGenerationRequest
): Promise<IdeaGenerationResponse> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');

  const response = await fetch(`${getApiBaseUrl()}/api/llm/generate-ideas`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(request),
  });
  if (!response.ok) throw new Error('Falha ao gerar ideias');
  return response.json();
}

/**
 * Gera sugestões de nome de canal via LLM configurada do usuário.
 * Retorna lista de nomes parseados da resposta.
 */
export async function generateChannelNames(niche: string): Promise<string[]> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');

  const prompt = `Liste exatamente 10 nomes de canal do YouTube para o nicho "${niche}".

Regras dos nomes:
- 1 a 4 palavras
- Fácil de pronunciar e lembrar
- Sem palavras genéricas como Canal, TV, Vídeos, Brasil
- Misture: alguns sérios/autoridade, outros criativos/curiosos
- Português ou inglês permitido

RESPONDA SOMENTE com a lista numerada, SEM nenhum outro texto antes ou depois:
1. Nome Aqui
2. Outro Nome
...
10. Décimo Nome`;

  const response = await fetch(`${getApiBaseUrl()}/api/llm/generate`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
    body: JSON.stringify({
      prompt,
      request_type: 'channel_name_suggestion',
      max_tokens: 2048,
      temperature: 0.9,
    }),
  });
  if (!response.ok) throw new Error('Falha ao gerar sugestões de nome');
  const data = await response.json();
  const raw: string = data.content ?? '';
  return raw
    .split('\n')
    .map((l: string) =>
      l
        .replace(/^\d+[\.\)]\s*/, '')
        .replace(/^[-•*]\s*/, '')
        .trim()
    )
    .filter(
      (l: string) =>
        l.length >= 2 && l.length <= 60 && !/^[0-9]/.test(l) && !l.toLowerCase().startsWith('nome')
    )
    .slice(0, 10);
}

/**
 * Gera sugestões de palavras-chave para o canal via LLM (mesmo fluxo que sugestão de nomes).
 * niche: nicho/subnicho do lançamento; channelName: nome do canal (opcional).
 */
export async function generateKeywordSuggestions(
  niche: string,
  channelName?: string
): Promise<string[]> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');

  const context = channelName ? `Canal: "${channelName}". Nicho: ${niche}.` : `Nicho: ${niche}.`;
  const prompt = `Sugira exatamente 15 palavras-chave ou frases curtas (2-4 palavras) para um canal do YouTube no nicho indicado. Foco em busca e descoberta no YouTube.

${context}

Regras:
- Termos que o público buscaria no YouTube (perguntas, temas, nomes de conceitos)
- Mix: termos de cauda longa e termos mais genéricos
- Português (BR) ou inglês conforme o nicho
- Sem aspas nem caracteres especiais
- Uma por linha

RESPONDA SOMENTE com a lista numerada, SEM outro texto:
1. palavra ou frase
2. outra frase
...
15. última sugestão`;

  const response = await fetch(`${getApiBaseUrl()}/api/llm/generate`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
    body: JSON.stringify({
      prompt,
      request_type: 'keyword_suggestion',
      max_tokens: 1024,
      temperature: 0.7,
    }),
  });
  if (!response.ok) throw new Error('Falha ao gerar sugestões de palavras-chave');
  const data = await response.json();
  const raw: string = data.content ?? '';
  return raw
    .split('\n')
    .map((l: string) =>
      l
        .replace(/^\d+[\.\)]\s*/, '')
        .replace(/^[-•*]\s*/, '')
        .trim()
    )
    .filter((l: string) => l.length >= 2 && l.length <= 80 && !/^[0-9]/.test(l))
    .slice(0, 15);
}

/**
 * Analisa o potencial de clique (CTR) de um título de YouTube.
 * Retorna pontuação, título melhorado e conceito de thumbnail.
 */
export async function analyzeCTR(request: CTRAdvisorRequest): Promise<CTRAdvisorResponse> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const response = await fetch(`${getApiBaseUrl()}/api/llm/ctr-advisor`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
    body: JSON.stringify(request),
  });
  if (!response.ok) throw new Error('Falha ao analisar CTR do título');
  return response.json();
}

/** Opções enviadas ao Motor F (`generate-visual-script`). */
export interface VisualScriptOptions {
  max_scenes?: number;
  max_workers?: number;
  parallel?: boolean;
  wpm?: number;
  batch_chunk?: number;
  /** Duração real da narração (s); a API reescala os timestamps das cenas para cobrir 0→valor. */
  narration_duration_sec?: number;
}

/**
 * Motor F: gera guia de cenas (Direção de Arte) a partir do roteiro de áudio.
 * Uma chamada LLM → JSON com muitas cenas curtas (retenção dark ~4–6s no corpo); timestamp_estimated, audio_segment, scene_prompt_en.
 */
export async function generateVisualScript(
  script: string,
  options?: VisualScriptOptions
): Promise<VisualScriptResponse> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const response = await fetch(`${getApiBaseUrl()}/api/llm/generate-visual-script`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
    body: JSON.stringify({ script, ...options }),
  });
  if (!response.ok) throw new Error('Falha ao gerar guia visual de cenas');
  return response.json();
}

/** Resposta da geração de thumbnail (Motor E: Standard = Imagen 4, Pro = Nano Banana 2). */
export interface ThumbnailGenerateResponse {
  image_url: string | null;
  download_url?: string | null;
  prompt_used: string;
  thumbnail_text: string | null;
  /** Conceito visual central usado (extraído do roteiro/título); exibir no Kit do vídeo. */
  thumbnail_concept_used?: string | null;
  model_used?: string;
  tier_at_generation?: 'standard' | 'pro' | 'cloudflare' | 'meta_ai';
  quota_remaining?: number;
  thumbnail_audit?: ThumbnailAudit | null;
}

/** Quota de thumbnails (free e pro) para o dia. */
export interface ThumbnailQuotaResponse {
  free: { used: number; limit: number; remaining: number };
  pro: { used: number; limit: number; remaining: number; available: boolean };
}

/** Item do histórico de thumbnails (Galeria de Versões). */
export interface ThumbnailHistoryItem {
  id: string;
  image_url: string;
  model_used: string;
  prompt_text: string;
  ctr_score: number | null;
  tier_at_generation: string;
  created_at: string | null;
}

/** Resposta da extração de texto de overlay a partir do roteiro. */
export interface ExtractThumbnailTextResponse {
  thumb_overlay_text: string;
  why: string | null;
  options: string[] | null;
}

/**
 * Extrai do roteiro as 3 palavras mais impactantes para overlay na thumbnail (Pergunta, Alívio, Segredo).
 * @param moreUrgency true quando o usuário clica em "Regenerar as frases" (mais urgência, menos formalidade).
 * @param language idioma do roteiro (ex: 'en', 'pt-BR') para que o overlay saia no mesmo idioma.
 */
export async function extractThumbnailText(
  script: string,
  moreUrgency?: boolean,
  language?: string | null
): Promise<ExtractThumbnailTextResponse> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const response = await fetch(`${getApiBaseUrl()}/api/llm/extract-thumbnail-text`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
    body: JSON.stringify({
      script,
      more_urgency: moreUrgency === true,
      ...(language != null && language !== '' ? { language } : {}),
    }),
  });
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error((err as { detail?: string }).detail ?? 'Falha ao extrair texto da thumbnail');
  }
  return response.json();
}

/** Resposta do Motor G: CTR Predictor (análise thumb + título). */
export interface CTRPredictResponse {
  score: number;
  status_key: 'flop_risk' | 'potencial' | 'viral_ready';
  strengths: string[];
  suggestion: string | null;
  tips: string[];
}

/**
 * Motor G: analisa thumbnail (image_url) + título com Gemini Vision. Retorna nota 0-100, status, pontos fortes, sugestão e dicas.
 */
export async function predictCTR(params: {
  image_url?: string;
  /** ID da imagem no storage (ex: 123_thumb_xxx.jpg); usa quando só download_url está disponível */
  image_id?: string;
  video_title: string;
}): Promise<CTRPredictResponse> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const body: { image_url?: string; image_id?: string; video_title: string } = {
    video_title: params.video_title,
  };
  if (params.image_url?.trim()) body.image_url = params.image_url.trim();
  if (params.image_id?.trim()) body.image_id = params.image_id.trim();
  const response = await fetch(`${getApiBaseUrl()}/api/llm/predict-ctr`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error((err as { detail?: string }).detail ?? 'Falha ao analisar CTR');
  }
  return response.json();
}

/** Resposta ao disparar geração assíncrona de thumbnail. */
export interface GenerateThumbnailAsyncResponse {
  task_id: string;
  message?: string;
  status_url: string;
}

/** Thumbnail Auto-Score (Groq Vision): resultado da auditoria pós-geração. */
export interface ThumbnailAudit {
  technical_score: number;
  readability: 'Good' | 'Bad';
  contrast_issue: boolean;
  /** Pontos fortes (o que funciona bem para CTR); preenchido pela Groq. */
  strong_points?: string | null;
  critique: string;
  fix_suggestion: string;
}

/** Metadados do resultado de geração de thumbnail (result_metadata do task status). */
export interface ThumbnailResultMetadata {
  prompt_used?: string;
  thumbnail_text?: string;
  thumbnail_concept_used?: string;
  model_used?: string;
  tier_at_generation?: string;
  thumbnail_audit?: ThumbnailAudit | null;
}

/** Status da tarefa de geração de imagem (thumbnail ou cena). */
export interface ImageTaskStatusResponse {
  task_id: string;
  task_type: string;
  status: 'pending' | 'processing' | 'completed' | 'failed';
  progress: number;
  current_step?: string | null;
  result_image_url?: string | null;
  result_download_url?: string | null;
  result_metadata?: ThumbnailResultMetadata | Record<string, unknown> | null;
  error_message?: string | null;
}

/**
 * Dispara geração de thumbnail em background. Use getImageTaskStatus(task_id) para polling.
 */
export async function generateThumbnailAsync(params: {
  title: string;
  niche?: string;
  subniche?: string;
  script?: string;
  thumbnail_text_hint?: string;
  model_tier?: 'pro' | 'cloudflare' | 'meta_ai';
  model?: string;
  aspect_ratio?: '16:9' | '9:16' | '1:1';
  project_id?: string;
  thumbnail_concept_used?: string;
}): Promise<GenerateThumbnailAsyncResponse> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const body: Record<string, unknown> = {
    title: params.title,
    niche: params.niche,
    subniche: params.subniche,
    script: params.script,
    thumbnail_text_hint: params.thumbnail_text_hint,
    model_tier: params.model_tier ?? 'pro',
    project_id: params.project_id,
    concept_only: false,
    thumbnail_concept_used: params.thumbnail_concept_used ?? undefined,
  };
  if (params.model?.trim()) body.model = params.model.trim();
  if (params.aspect_ratio && ['16:9', '9:16', '1:1'].includes(params.aspect_ratio))
    body.aspect_ratio = params.aspect_ratio;
  const response = await fetch(`${getApiBaseUrl()}/api/llm/generate-thumbnail-async`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error((err as { detail?: string }).detail ?? 'Falha ao iniciar geração de thumbnail');
  }
  return response.json();
}

/**
 * Consulta status da tarefa de geração de imagem (thumbnail ou cena).
 */
export async function getImageTaskStatus(taskId: string): Promise<ImageTaskStatusResponse> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const response = await fetch(
    `${getApiBaseUrl()}/api/llm/image-task-status/${encodeURIComponent(taskId)}`,
    {
      headers: { Authorization: `Bearer ${token}` },
    }
  );
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error((err as { detail?: string }).detail ?? 'Falha ao consultar status');
  }
  return response.json();
}

/** Aguarda até status completed | failed ou timeout (Meta AI / async no mesmo endpoint de status). */
export async function waitImageTaskUntilTerminal(
  taskId: string,
  options?: { intervalMs?: number; timeoutMs?: number }
): Promise<ImageTaskStatusResponse> {
  const intervalMs = options?.intervalMs ?? 2500;
  const timeoutMs = options?.timeoutMs ?? 900_000;
  const deadline = Date.now() + timeoutMs;
  let last: ImageTaskStatusResponse | null = null;
  while (Date.now() < deadline) {
    last = await getImageTaskStatus(taskId);
    if (last.status === 'completed' || last.status === 'failed') return last;
    await new Promise((r) => setTimeout(r, intervalMs));
  }
  const stuck =
    last?.status === 'pending' || last?.status === 'processing'
      ? `A tarefa ficou em “${last.status}” até ao limite de tempo. Para Meta AI, confirme que o contentor meta_ai_worker está a correr (make dev / compose) e que API e worker usam o mesmo REDIS_URL.`
      : null;
  throw new Error(
    last?.error_message ||
      stuck ||
      'Tempo esgotado ao aguardar a tarefa. Confirme o worker meta_ai_worker e o Redis.'
  );
}

export interface MetaAiKitAvailability {
  /** True quando sessão Playwright + fila estão OK no processo da API. */
  available: boolean;
  /** Toggle Admin / env: UI do Kit pode mostrar opções Meta mesmo se `available` for false. */
  feature_enabled?: boolean;
  erro_codigo?: string | null;
}

export async function getMetaAiKitAvailability(): Promise<MetaAiKitAvailability> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const response = await fetch(`${getApiBaseUrl()}/api/meta-ai/kit/availability`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error((err as { detail?: string }).detail ?? 'Falha ao consultar Meta AI');
  }
  return response.json();
}

/** Cena Meta numa sessão: imagem + vídeo (o worker anexa o frame gerado ao modo vídeo). */
export async function startMetaAiKitScene(params: {
  prompt: string;
  video_prompt?: string;
  aspect_ratio?: '16:9' | '9:16' | '1:1';
  project_id?: string;
  image_timeout_s?: number;
  video_timeout_s?: number;
}): Promise<{ task_id: string; status_url: string }> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const body: Record<string, unknown> = { prompt: params.prompt };
  if (params.video_prompt?.trim()) body.video_prompt = params.video_prompt.trim();
  if (params.aspect_ratio) body.aspect_ratio = params.aspect_ratio;
  if (params.project_id?.trim()) body.project_id = params.project_id.trim();
  if (params.image_timeout_s != null) body.image_timeout_s = params.image_timeout_s;
  if (params.video_timeout_s != null) body.video_timeout_s = params.video_timeout_s;
  const response = await fetch(`${getApiBaseUrl()}/api/meta-ai/kit/generate-scene`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error((err as { detail?: string }).detail ?? 'Falha ao iniciar cena Meta AI');
  }
  return response.json();
}

export async function startMetaAiKitImage(params: {
  prompt: string;
  aspect_ratio?: '16:9' | '9:16' | '1:1';
  project_id?: string;
  timeout_s?: number;
}): Promise<{ task_id: string; status_url: string }> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const body: Record<string, unknown> = { prompt: params.prompt };
  if (params.aspect_ratio) body.aspect_ratio = params.aspect_ratio;
  if (params.project_id?.trim()) body.project_id = params.project_id.trim();
  if (params.timeout_s != null) body.timeout_s = params.timeout_s;
  const response = await fetch(`${getApiBaseUrl()}/api/meta-ai/kit/generate-image`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error((err as { detail?: string }).detail ?? 'Falha ao iniciar imagem Meta AI');
  }
  return response.json();
}

export async function startMetaAiKitVideo(params: {
  prompt: string;
  /** ID da imagem já gravada (ex. path após /api/llm/generated-image/) — anima esse frame no Meta. */
  source_image_id?: string;
  aspect_ratio?: '16:9' | '9:16' | '1:1';
  project_id?: string;
  timeout_s?: number;
}): Promise<{ task_id: string; status_url: string }> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const body: Record<string, unknown> = { prompt: params.prompt };
  if (params.source_image_id?.trim()) body.source_image_id = params.source_image_id.trim();
  if (params.aspect_ratio) body.aspect_ratio = params.aspect_ratio;
  if (params.project_id?.trim()) body.project_id = params.project_id.trim();
  if (params.timeout_s != null) body.timeout_s = params.timeout_s;
  const response = await fetch(`${getApiBaseUrl()}/api/meta-ai/kit/generate-video`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error((err as { detail?: string }).detail ?? 'Falha ao iniciar vídeo Meta AI');
  }
  return response.json();
}

/** Apaga ficheiros de cena no storage (R2/disco); envie os IDs extraídos das URLs do kit. */
export async function deleteKitViralSceneAssets(params: {
  image_ids: string[];
  video_ids: string[];
}): Promise<{ deleted_images: number; deleted_videos: number }> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const response = await fetch(`${getApiBaseUrl()}/api/starter/kit-viral/delete-scene-assets`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
    body: JSON.stringify({
      image_ids: params.image_ids ?? [],
      video_ids: params.video_ids ?? [],
    }),
  });
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error((err as { detail?: string }).detail ?? 'Falha ao apagar cenas no servidor');
  }
  return response.json();
}

// -------------------------
// Vídeo final (Engine JSON)
// -------------------------

export interface VideoGenerateFromJsonResponse {
  task_id: string;
  status_url: string;
}

export interface VideoTaskStatusResponse {
  task_id: string;
  status: 'pending' | 'processing' | 'completed' | 'failed';
  progress: number;
  current_step?: string | null;
  output_files?: string[] | null;
  error_message?: string | null;
}

/**
 * Dispara geração de vídeo final a partir do JSON de grupos/cenas/elementos.
 * narration_path: path relativo do áudio já salvo no backend (ex.: narration_async_xxx.mp3). Worker lê de storage/audio.
 */
/** Estratégia efetiva de render (DB/admin + env); alinha validação do Kit com o worker. */
export async function getEffectiveVideoRenderStrategy(): Promise<{
  video_render_strategy: string
  embed_subtitles: boolean
}> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const response = await fetch(`${getApiBaseUrl()}/api/video/effective-render-strategy`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error(
      (err as { detail?: string }).detail ?? 'Falha ao obter estratégia de renderização'
    );
  }
  return response.json();
}

export async function generateFinalVideoFromJson(params: {
  config: unknown[];
  project_id?: string;
  narration_path?: string;
  subtitles_paragraphs?: string[];
}): Promise<VideoGenerateFromJsonResponse> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const body: Record<string, unknown> = {
    config: params.config,
    project_id: params.project_id,
    narration_path: params.narration_path,
  };
  if (Array.isArray(params.subtitles_paragraphs) && params.subtitles_paragraphs.length) {
    body.subtitles_paragraphs = params.subtitles_paragraphs;
  }
  const response = await fetch(`${getApiBaseUrl()}/api/video/generate-from-json`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error((err as { detail?: string }).detail ?? 'Falha ao iniciar geração de vídeo');
  }
  return response.json();
}

/**
 * Consulta status da tarefa de geração de vídeo.
 */
export async function getVideoTaskStatus(taskId: string): Promise<VideoTaskStatusResponse> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const response = await fetch(
    `${getApiBaseUrl()}/api/video/generation-status/${encodeURIComponent(taskId)}`,
    {
      headers: { Authorization: `Bearer ${token}` },
    }
  );
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error((err as { detail?: string }).detail ?? 'Falha ao consultar status do vídeo');
  }
  return response.json();
}

/** Preset visual de burn-in no stitch (alinhado a ``app.video.domain.styles``). */
export type StitchSubtitleStyle = 'subtitle' | 'viral' | 'impact';

export interface RenderStitchCueInput {
  word?: string;
  text?: string;
  start: number;
  end: number;
}

export interface RenderStitchSegmentInput {
  index: number;
  audio_path: string;
  /** Início (s) na faixa de narração partilhada (fatiar com FFmpeg ``atrim=start:end``). */
  audio_start_sec?: number;
  visual_path: string;
  duration_sec: number;
  asset_type?: 'video' | 'image';
  subtitle_text?: string | null;
  cues?: RenderStitchCueInput[];
}

export interface RenderStitchBackgroundMusicInput {
  source: string;
  volume?: number;
  ducking?: boolean;
}

export interface RenderStitchRequestBody {
  segments: RenderStitchSegmentInput[];
  failed_indices?: number[];
  allow_partial_render?: boolean;
  burn_subtitles?: boolean;
  subtitle_style?: StitchSubtitleStyle | string;
  background_music?: RenderStitchBackgroundMusicInput;
  project_id?: string;
  output_format?: string;
  resolution?: string;
}

export interface RenderStitchEnqueueResponse {
  task_id: string;
  status_url: string;
}

export interface RenderStitchStatusResponse {
  task_id: string;
  status: string;
  progress: number;
  current_step?: string | null;
  result_video_path?: string | null;
  download_url?: string | null;
  error_message?: string | null;
}

/**
 * Enfileira colagem FFmpeg por beat (``POST /api/video/render-stitch``).
 * ``subtitle_style``: ``subtitle`` (padrão), ``viral`` (centro/amarelo), ``impact`` (inferior/grande).
 */
export async function enqueueRenderStitch(
  body: RenderStitchRequestBody
): Promise<RenderStitchEnqueueResponse> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const response = await fetch(`${getApiBaseUrl()}/api/video/render-stitch`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error((err as { detail?: string }).detail ?? 'Falha ao enfileirar render stitch');
  }
  return response.json();
}

export async function getRenderStitchStatus(taskId: string): Promise<RenderStitchStatusResponse> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const response = await fetch(
    `${getApiBaseUrl()}/api/video/render-stitch-status/${encodeURIComponent(taskId)}`,
    { headers: { Authorization: `Bearer ${token}` } }
  );
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error((err as { detail?: string }).detail ?? 'Falha ao consultar status do stitch');
  }
  return response.json();
}

/**
 * Baixa vídeo gerado via API (envia token para evitar "Token de autenticação necessário").
 */
export async function downloadGeneratedVideo(pathOrUrl: string): Promise<void> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const url = pathOrUrl.startsWith('http') ? pathOrUrl : `${getApiBaseUrl()}${pathOrUrl}`;
  const res = await fetch(url, { headers: { Authorization: `Bearer ${token}` } });
  if (!res.ok) throw new Error('Falha ao baixar vídeo');
  const blob = await res.blob();
  const name = pathOrUrl.split('/').pop() || 'video.mp4';
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = name;
  a.click();
  URL.revokeObjectURL(a.href);
}

/** Parâmetros para Regeneração Estratégica (thumbnail-pivot): Groq analisa thumb + feedback e gera nova versão. */
export interface ThumbnailPivotParams {
  feedback: string;
  overlay_text?: string;
  current_image_url: string;
  project_id?: string;
  niche?: string;
  archetype?: string;
}

/**
 * Regeneração Estratégica (async, igual ao Gerar Viral). Dispara o pivot em background.
 * Use getImageTaskStatus(task_id) para polling até status === 'completed'.
 */
export const thumbnailPivotAsync = async (
  params: ThumbnailPivotParams
): Promise<GenerateThumbnailAsyncResponse> => {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const body: Record<string, string | undefined> = {
    feedback: params.feedback.trim(),
    current_image_url: params.current_image_url,
    overlay_text: params.overlay_text ?? undefined,
    project_id: params.project_id ?? undefined,
    niche: params.niche ?? undefined,
    archetype: params.archetype ?? undefined,
  };
  const response = await fetch(`${getApiBaseUrl()}/api/llm/thumbnail-pivot-async`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error((err as { detail?: string }).detail ?? 'Falha na Regeneração Estratégica');
  }
  return response.json();
};

/** Item de variação retornado por getThumbnailVariations. */
export interface ThumbnailVariationItem {
  video_title: string;
  visual_hook: string;
  image_prompt: string;
  text_overlay: string;
  thumbnail_type?: string | null;
  emotion?: string | null;
  ctr_score?: number | null;
}

/** Resposta de POST /api/thumbnails/generate. */
export interface ThumbnailVariationsResponse {
  video_title: string;
  thumbnails: ThumbnailVariationItem[];
}

/**
 * Gera variações de ideias de thumbnail (Thumbnail Prompt Engine). Não gera imagem; retorna N ideias (visual_hook + image_prompt + text_overlay) para o usuário escolher e depois gerar com Motor E.
 */
export async function getThumbnailVariations(params: {
  video_title: string;
  niche?: string | null;
  variations?: number;
  /** Idioma do canal (ex.: pt-BR); alinha overlays e ganchos ao roteiro. */
  language?: string | null;
  /** Trecho do roteiro para detetar idioma se `language` não for enviado. */
  script_sample?: string | null;
}): Promise<ThumbnailVariationsResponse> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const body: {
    video_title: string;
    niche?: string;
    variations?: number;
    language?: string;
    script_sample?: string;
  } = {
    video_title: params.video_title.trim(),
    variations: Math.min(20, Math.max(1, params.variations ?? 5)),
  };
  if (params.niche?.trim()) body.niche = params.niche.trim();
  if (params.language?.trim()) body.language = params.language.trim();
  if (params.script_sample?.trim())
    body.script_sample = params.script_sample.trim().slice(0, 100_000);
  const response = await fetch(`${getApiBaseUrl()}/api/thumbnails/generate`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error((err as { detail?: string }).detail ?? 'Falha ao gerar ideias de thumbnail');
  }
  return response.json();
}

/**
 * Gera thumbnail viral com IA (Motor E híbrido).
 * model_tier: 'standard' = Imagen 4 (25/dia, grátis) | 'pro' = Nano Banana 2 (requer plano + API key).
 */
export async function generateThumbnail(params: {
  title: string;
  niche?: string;
  subniche?: string;
  /** Roteiro do vídeo: usado para extrair elemento visual central (thumb única por conteúdo). */
  script?: string;
  thumbnail_text_hint?: string;
  model_tier?: 'pro' | 'cloudflare' | 'meta_ai';
  /** ID do modelo Workers AI quando model_tier=cloudflare (thumb + imagens de cenas). */
  model?: string;
  /** Proporção: 16:9 (vídeo), 9:16 (Shorts), 1:1. Default 16:9. */
  aspect_ratio?: '16:9' | '9:16' | '1:1';
  project_id?: string;
  /** Só gera o conceito/prompt (etapa 1); não gera imagem nem consome quota. */
  concept_only?: boolean;
  /** Conceito já gerado na etapa 1; enviar ao gerar a imagem (etapa 2). */
  thumbnail_concept_used?: string;
}): Promise<ThumbnailGenerateResponse> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const body: Record<string, unknown> = {
    title: params.title,
    niche: params.niche,
    subniche: params.subniche,
    script: params.script,
    thumbnail_text_hint: params.thumbnail_text_hint,
    model_tier: params.model_tier ?? 'standard',
    project_id: params.project_id,
    concept_only: params.concept_only ?? false,
    thumbnail_concept_used: params.thumbnail_concept_used ?? undefined,
  };
  if (params.model?.trim()) body.model = params.model.trim();
  if (params.aspect_ratio && ['16:9', '9:16', '1:1'].includes(params.aspect_ratio))
    body.aspect_ratio = params.aspect_ratio;
  const response = await fetch(`${getApiBaseUrl()}/api/llm/generate-thumbnail`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error((err as { detail?: string }).detail ?? 'Falha ao gerar thumbnail');
  }
  return response.json();
}

/**
 * Gera imagem a partir de um prompt (Cloudflare Workers AI).
 * model = ID do Workers AI (ex.: @cf/black-forest-labs/flux-1-schnell). Opcional; o worker usa padrão se omitido.
 * Retorna image_url (data URL ou preview) e download_url (para salvar no disco, se storage ativo).
 */
export async function generateImage(params: {
  prompt: string;
  model?: string;
  /** Proporção: 16:9 (vídeo), 9:16 (Shorts), 1:1. Default 16:9. */
  aspect_ratio?: '16:9' | '9:16' | '1:1';
  /** ID do projeto/vídeo para organizar no storage (ex: kit_viral_launchId_d1_v0) */
  project_id?: string;
  /** Alinhado ao JSON de vídeo (grupo). Default full-hd. */
  video_resolution?: 'full-hd' | 'hd' | 'sd';
  /** Se false, envia ao R2 os bytes crus do worker (sem redimensionar ao frame). Default true na API. */
  normalize_to_video_frame?: boolean;
}): Promise<{ image_url: string; download_url?: string | null }> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const body: Record<string, string | boolean> = {
    prompt: params.prompt,
  };
  if (params.model?.trim()) body.model = params.model.trim();
  if (params.aspect_ratio && ['16:9', '9:16', '1:1'].includes(params.aspect_ratio))
    body.aspect_ratio = params.aspect_ratio;
  if (params.project_id?.trim()) body.project_id = params.project_id.trim();
  if (params.video_resolution) body.video_resolution = params.video_resolution;
  if (params.normalize_to_video_frame === false) body.normalize_to_video_frame = false;
  const response = await fetch(`${getApiBaseUrl()}/api/llm/generate-image`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error((err as { detail?: string }).detail ?? 'Falha ao gerar imagem');
  }
  return response.json();
}

/** Quota de geração de thumbnail (free/pro) para o dia. */
export async function getThumbnailQuota(): Promise<ThumbnailQuotaResponse> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const response = await fetch(`${getApiBaseUrl()}/api/llm/thumbnail-quota`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!response.ok) throw new Error('Falha ao obter quota de thumbnails');
  return response.json();
}

export interface ImageProvidersAvailability {
  cloudflare: { enabled: boolean }
  pro: { enabled: boolean; available: boolean }
  meta_ai: { enabled: boolean; available: boolean; erro_codigo?: string | null }
}

/** Provedores de imagem disponíveis para o Kit Viral (com toggles do Admin). */
export async function getImageProvidersAvailability(): Promise<ImageProvidersAvailability> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const response = await fetch(`${getApiBaseUrl()}/api/llm/image-providers`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!response.ok) throw new Error('Falha ao consultar provedores de imagem');
  return response.json();
}

/** Histórico de thumbnails (Galeria de Versões). */
export async function getThumbnailHistory(params?: {
  project_id?: string;
  limit?: number;
}): Promise<{ items: ThumbnailHistoryItem[] }> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const search = new URLSearchParams();
  if (params?.project_id) search.set('project_id', params.project_id);
  if (params?.limit) search.set('limit', String(params.limit));
  const qs = search.toString();
  const response = await fetch(
    `${getApiBaseUrl()}/api/llm/thumbnail-history${qs ? `?${qs}` : ''}`,
    { headers: { Authorization: `Bearer ${token}` } }
  );
  if (!response.ok) throw new Error('Falha ao carregar histórico de thumbnails');
  return response.json();
}

/** Remove um item da Galeria de Versões (histórico). */
export async function deleteThumbnailFromHistory(
  historyId: string
): Promise<{ ok: boolean; id: string }> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const response = await fetch(
    `${getApiBaseUrl()}/api/llm/thumbnail-history/${encodeURIComponent(historyId)}`,
    {
      method: 'DELETE',
      headers: { Authorization: `Bearer ${token}` },
    }
  );
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error((err as { detail?: string }).detail ?? 'Falha ao excluir da galeria');
  }
  return response.json();
}

/**
 * Gera e baixa o PDF do Guia Viral de Produção (SyncEngine + Estratégia de Thumbnail).
 * Retorna o blob do PDF; o caller deve disparar o download (ex.: link com download attribute).
 */
export async function exportProductionGuide(params: {
  script: string;
  scenes: VisualSceneItem[];
  thumbnail_concept?: string;
  thumbnail_text?: string;
  dark_mode?: boolean;
}): Promise<Blob> {
  const token = getStoredToken();
  if (!token) throw new Error('Usuário não autenticado');
  const response = await fetch(`${getApiBaseUrl()}/api/llm/export-production-guide`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
    body: JSON.stringify({
      script: params.script,
      scenes: params.scenes,
      thumbnail_concept: params.thumbnail_concept ?? '',
      thumbnail_text: params.thumbnail_text ?? '',
      dark_mode: params.dark_mode ?? false,
    }),
  });
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error((err as { detail?: string }).detail ?? 'Falha ao gerar PDF do guia');
  }
  return response.blob();
}
