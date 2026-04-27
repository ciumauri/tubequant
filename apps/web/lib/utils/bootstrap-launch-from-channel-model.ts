/**
 * Cria um lançamento a partir do Raio-X (modelagem) de um canal:
 * nome, nicho/subnicho sugeridos, canal no otimizador e validação Dia 1
 * (alerta + 3 keywords dos pilares + 3 vídeos de referência como favoritos).
 */
import type { ChannelModelResponse } from '@/lib/api/channels';
import { addChannel } from '@/lib/api/channels';
import {
  createLaunch,
  getNiches,
  getSubnichesByNicheId,
  markAlertViewed,
  toggleKeywordFavorite,
  toggleOutlierFavorite,
  updateLaunch,
} from '@/lib/api/starter';
import type { NicheWithScore, SubnicheWithScore } from '@/lib/api/starter';
import { autoCategorizeChannel } from '@/lib/utils/category-auto';

function normalizeText(s: string): string {
  return s
    .toLowerCase()
    .normalize('NFD')
    .replace(/\p{M}/gu, '')
    .replace(/[^\p{L}\p{N}\s]/gu, ' ');
}

function tokenScore(corpus: string, phrase: string): number {
  const c = normalizeText(corpus);
  const p = normalizeText(phrase).trim();
  if (!p || p.length < 2) return 0;
  let score = 0;
  if (c.includes(p) || p.includes(c)) score += 12;
  const words = p.split(/\s+/).filter((w) => w.length >= 3);
  for (const w of words) {
    if (c.includes(w)) score += 3;
  }
  if (p.length >= 4 && p.split(/\s+/).length === 1 && c.includes(p)) score += 4;
  return score;
}

/** Nicho/subnicho do catálogo que melhor se alinha ao título, pilares e títulos de amostra. */
export async function matchNicheSubnicheFromModel(
  channelTitle: string,
  pillars: Array<{ topic_label?: string }>,
  sampleTitles: string[]
): Promise<{ niche_id: number; subniche_id?: number; nicheName: string; subnicheName?: string } | null> {
  const titlesJoined = sampleTitles.slice(0, 8).join(' ');
  const cat = autoCategorizeChannel(channelTitle, titlesJoined);
  const pillarText = pillars.map((p) => (p.topic_label || '').trim()).join(' ');
  let corpus = `${channelTitle} ${pillarText} ${titlesJoined}`;
  if (cat) corpus += ` ${cat}`;

  const { niches } = await getNiches({ limit: 120, sort_by: 'score', order: 'desc' });
  if (!niches?.length) return null;

  let best: { niche: NicheWithScore; score: number } | null = null;
  for (const n of niches) {
    const id = typeof n.id === 'string' ? parseInt(n.id, 10) : Number(n.id);
    if (Number.isNaN(id)) continue;
    let s = tokenScore(corpus, n.name);
    if (n.category) s += tokenScore(corpus, n.category) * 0.45;
    if (!best || s > best.score) best = { niche: n, score: s };
  }
  if (!best || best.score < 3) return null;

  const nicheId = typeof best.niche.id === 'string' ? parseInt(best.niche.id, 10) : Number(best.niche.id);
  if (Number.isNaN(nicheId)) return null;

  let subniche_id: number | undefined;
  let subnicheName: string | undefined;
  try {
    const { subniches } = await getSubnichesByNicheId(nicheId, { limit: 50 });
    let bestSub: { sn: SubnicheWithScore; score: number } | null = null;
    for (const sn of subniches || []) {
      const sid = typeof sn.id === 'string' ? parseInt(String(sn.id), 10) : Number(sn.id);
      if (Number.isNaN(sid)) continue;
      const s = tokenScore(corpus, sn.name);
      if (!bestSub || s > bestSub.score) bestSub = { sn, score: s };
    }
    if (bestSub && bestSub.score >= 2) {
      const sid = typeof bestSub.sn.id === 'string' ? parseInt(String(bestSub.sn.id), 10) : Number(bestSub.sn.id);
      if (!Number.isNaN(sid)) {
        subniche_id = sid;
        subnicheName = bestSub.sn.name;
      }
    }
  } catch {
    /* sem subnichos */
  }

  return {
    niche_id: nicheId,
    subniche_id,
    nicheName: best.niche.name,
    subnicheName,
  };
}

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

export type BootstrapLaunchFromModelResult = {
  launchId: string;
  nicheMatched: boolean;
  nicheLabel?: string;
};

/**
 * Cria lançamento ativo, opcionalmente nicho/subnicho, canal no otimizador,
 * favoritos Dia 1 e alerta lido. Não gera roteiros nem plano de conteúdo.
 */
export async function bootstrapLaunchFromChannelModel(
  model: ChannelModelResponse,
  options?: { skipAddToTracker?: boolean }
): Promise<BootstrapLaunchFromModelResult> {
  const nameBase = (model.channel_title || 'Canal').trim() || 'Meu lançamento';
  const name = `Lançamento: ${nameBase}`.slice(0, 200);

  const launch = await createLaunch({ name, target_market: 'BR' });
  const launchId = launch.id;

  const match = await matchNicheSubnicheFromModel(
    model.channel_title || '',
    model.pillars || [],
    (model.top_videos || []).map((v) => v.title || '').filter(Boolean)
  );

  const patch: {
    niche_id?: number;
    subniche_id?: number;
    optimizer_channel_ids: string[];
  } = { optimizer_channel_ids: [model.channel_id] };
  if (match) {
    patch.niche_id = match.niche_id;
    if (match.subniche_id != null) patch.subniche_id = match.subniche_id;
  }
  await updateLaunch(launchId, patch);

  if (!options?.skipAddToTracker) {
    try {
      const cat = autoCategorizeChannel(model.channel_title || '', '');
      await addChannel(model.channel_id, cat || undefined);
    } catch {
      /* já rastreado ou erro de API — segue */
    }
  }

  await markAlertViewed(launchId);

  const kws = distinctKeywords(model.pillars || [], model.channel_title || '');
  for (const kw of kws) {
    await toggleKeywordFavorite(launchId, kw, null, null, null, null);
  }

  const videos = (model.top_videos || []).filter((v) => v.id).slice(0, 3);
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

  const nicheLabel = match
    ? match.subnicheName
      ? `${match.nicheName} › ${match.subnicheName}`
      : match.nicheName
    : undefined;

  return {
    launchId,
    nicheMatched: Boolean(match),
    nicheLabel,
  };
}
