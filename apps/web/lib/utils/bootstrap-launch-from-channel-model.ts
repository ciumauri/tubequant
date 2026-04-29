/**
 * Cria um lançamento a partir do Raio-X (modelagem) de um canal:
 * nome, nicho/subnicho (match genérico no backend sobre todo o catálogo),
 * canal no otimizador e validação Dia 1.
 */
import type { ChannelModelResponse } from '@/lib/api/channels';
import { addChannel, modelChannel } from '@/lib/api/channels';
import {
  bootstrapLaunchFromChannel,
  matchNicheFromSignals,
  markAlertViewed,
  saveLaunchStateNiche,
  toggleKeywordFavorite,
  toggleOutlierFavorite,
  updateLaunch,
  updateLaunchRoadmapTask,
} from '@/lib/api/starter';
import { autoCategorizeChannel } from '@/lib/utils/category-auto';
import {
  NICHE_MODEL_VIDEO_COUNT_MAX,
  NICHE_MODEL_VIDEO_COUNT_MIN,
  getTargetDurationRangeForNicheNames,
  selectTopVideosForNicheModeling,
} from '@/lib/utils/niche-video-modeling';

function formatViewsLabel(n: number): string {
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M visualizações`;
  if (n >= 1_000) return `${(n / 1_000).toFixed(1)}K visualizações`;
  return `${n} visualizações`;
}

function distinctKeywords(pillars: Array<{ topic_label?: string }>, channelTitle: string): string[] {
  const fromPillars = pillars.map((p) => (p.topic_label || '').trim()).filter(Boolean);
  const seen = new Set<string>();
  const out: string[] = [];
  for (const k of fromPillars) {
    const key = k.toLowerCase();
    if (seen.has(key)) continue;
    seen.add(key);
    out.push(k);
    if (out.length >= 3) break;
  }
  const words = channelTitle
    .split(/\s+/)
    .map((w) => w.replace(/[^\p{L}\p{N}-]/gu, '').trim())
    .filter((w) => w.length >= 4);
  for (const w of words) {
    const key = w.toLowerCase();
    if (seen.has(key)) continue;
    seen.add(key);
    out.push(w);
    if (out.length >= 3) break;
  }
  const fallbacks = ['conteúdo youtube', 'pesquisa nicho', 'vídeos canal'];
  for (const kw of fallbacks) {
    if (out.length >= 3) break;
    const key = kw.toLowerCase();
    if (seen.has(key)) continue;
    seen.add(key);
    out.push(kw);
  }
  return out.slice(0, 3);
}

export type NicheMatchSource = 'lexical_niche' | 'lexical_subniche' | 'opportunity_fallback';

export type BootstrapLaunchFromModelResult = {
  launchId: string;
  nicheMatched: boolean;
  nicheLabel?: string;
  nicheMatchSource?: NicheMatchSource;
};

export type BootstrapLaunchFromModelOptions = {
  skipAddToTracker?: boolean;
  /** Nome do lançamento; se vazio, usa "Lançamento: {título do canal}". */
  name?: string;
  target_market?: 'BR' | 'GLOBAL';
};

/**
 * Cria lançamento ativo, nicho/subnicho via API (catálogo completo), canal no otimizador,
 * favoritos Dia 1 e alerta lido. Não gera roteiros nem plano de conteúdo.
 */
export async function bootstrapLaunchFromChannelModel(
  model: ChannelModelResponse,
  options?: BootstrapLaunchFromModelOptions
): Promise<BootstrapLaunchFromModelResult> {
  const nameBase = (model.channel_title || 'Canal').trim() || 'Meu lançamento';
  const custom = (options?.name ?? '').trim();
  const name = (custom.length > 0 ? custom : `Lançamento: ${nameBase}`).slice(0, 200);
  const targetMarket = options?.target_market === 'GLOBAL' ? 'GLOBAL' : 'BR';

  const launch = await bootstrapLaunchFromChannel({
    channel_url_or_id: model.channel_id,
    name,
    target_market: targetMarket,
  });
  const launchId = launch.id;

  let match: {
    niche_id: number;
    subniche_id?: number;
    nicheName: string;
    subnicheName?: string;
  } | null = null;
  let nicheMatchSource: NicheMatchSource | undefined;

  /** O bootstrap no servidor já grava nicho + otimizador; não chamar de novo match-from-signals
   *  (só piora: lexical sem os mesmos sinais do bootstrap sobrescrevia com Psicologia etc.). */
  if (launch.niche_id != null) {
    match = {
      niche_id: launch.niche_id,
      subniche_id: launch.subniche_id ?? undefined,
      nicheName: (launch.niche_name || '').trim() || 'Niche',
      subnicheName: launch.subniche_name?.trim() || undefined,
    };
    nicheMatchSource = launch.subniche_id != null ? 'lexical_subniche' : 'lexical_niche';
  } else {
    try {
      const api = await matchNicheFromSignals({
        channel_title: model.channel_title || '',
        channel_description: model.channel_description || '',
        topic_categories: model.channel_topic_categories || [],
        pillar_labels: (model.pillars || []).map((p) => (p.topic_label || '').trim()).filter(Boolean),
        sample_titles: (model.top_videos || []).map((v) => v.title || '').filter(Boolean).slice(0, 40),
        sample_descriptions: (model.top_videos || [])
          .map((v) => (v.description || '').trim())
          .filter(Boolean)
          .slice(0, 40),
      });
      match = {
        niche_id: api.niche_id,
        subniche_id: api.subniche_id ?? undefined,
        nicheName: api.niche_name,
        subnicheName: api.subniche_name ?? undefined,
      };
      if (api.matched_by === 'opportunity_fallback') nicheMatchSource = 'opportunity_fallback';
      else if (api.matched_by === 'subniche') nicheMatchSource = 'lexical_subniche';
      else nicheMatchSource = 'lexical_niche';
      await updateLaunch(launchId, {
        niche_id: match.niche_id,
        ...(match.subniche_id != null ? { subniche_id: match.subniche_id } : {}),
        optimizer_channel_ids: [model.channel_id],
      });
    } catch {
      match = null;
      nicheMatchSource = undefined;
    }
  }

  if (match) {
    try {
      await saveLaunchStateNiche(match.niche_id, match.subniche_id);
    } catch {
      /* launch já atualizado */
    }
  }

  if (!options?.skipAddToTracker) {
    try {
      const cat = autoCategorizeChannel(model.channel_title || '', '');
      await addChannel(model.channel_id, cat || undefined);
    } catch {
      /* já rastreado ou erro */
    }
  }

  await markAlertViewed(launchId);

  const kws = distinctKeywords(model.pillars || [], model.channel_title || '');
  for (const kw of kws) {
    await toggleKeywordFavorite(launchId, kw, null, null, null, null);
  }

  const durationWindow = getTargetDurationRangeForNicheNames(
    match?.nicheName ?? '',
    match?.subnicheName
  );
  const videos = selectTopVideosForNicheModeling(
    (model.top_videos || []).filter((v) => v.id),
    durationWindow,
    { minCount: NICHE_MODEL_VIDEO_COUNT_MIN, maxCount: NICHE_MODEL_VIDEO_COUNT_MAX }
  );
  const chTitle = model.channel_title || '';
  for (const v of videos) {
    const views = Number(v.view_count) || 0;
    const thumb = v.thumbnail_url || '';
    await toggleOutlierFavorite(launchId, v.id, {
      title: v.title ?? null,
      thumbnail_url: thumb || null,
      channel_title: chTitle || null,
      view_count_text: formatViewsLabel(views),
      published_time_text: v.published_at ? String(v.published_at).slice(0, 10) : null,
    });
  }

  /* Marcar no roadmap: confirmação de nicho (Dia 2 na lista) e validação Dia 1 — ordem day_2 antes de day_1 (bloqueio). */
  try {
    if (match) {
      await updateLaunchRoadmapTask({ task_id: 'day_2_niche', status: 'completed' });
    }
    await updateLaunchRoadmapTask({ task_id: 'day_1_niche', status: 'completed' });
  } catch {
    /* não bloquear criação do lançamento */
  }

  const nicheLabel = match
    ? match.subnicheName
      ? `${match.nicheName} › ${match.subnicheName}`
      : match.nicheName
    : undefined;

  return {
    launchId,
    nicheMatched: Boolean(match),
    nicheLabel,
    nicheMatchSource,
  };
}

/**
 * Mesmo fluxo que Descoberta de Canais: modela o canal (Raio-X) e aplica bootstrap + Dia 1.
 * Usar nos modais "Criar lançamento" quando o usuário informa URL/handle do YouTube.
 */
export async function createLaunchFromChannelUrlLikeDiscovery(
  channelUrlOrId: string,
  params: { name?: string; target_market?: 'BR' | 'GLOBAL' }
): Promise<BootstrapLaunchFromModelResult> {
  const model = await modelChannel(channelUrlOrId);
  return bootstrapLaunchFromChannelModel(model, {
    name: params.name,
    target_market: params.target_market,
  });
}
