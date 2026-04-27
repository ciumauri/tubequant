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
  saveLaunchStateNiche,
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

/** Palavras curtas (2 chars) comuns em pilares EN que batem com nichos PT */
const SHORT_TOKEN_SYNONYMS: Record<string, string> = {
  ia: 'inteligencia artificial tecnologia',
  tv: 'televisao entretenimento',
  pc: 'tecnologia computador',
  ai: 'inteligencia artificial',
};

/** Enriquece o texto com termos PT/relacionados para alinhar pilares EN ao catálogo em português */
function expandDomainHints(raw: string): string {
  const t = `${raw}`.toLowerCase();
  const chunks: string[] = [];
  const rules: [RegExp, string][] = [
    [
      /\b(flight|aviation|airline|airport|boeing|airbus|emirates|pilot|plane|aircraft|a380|787|737)\b/i,
      'aviacao aviao aeroporto viagem transporte noticias mundo',
    ],
    [/\b(news|breaking|journalis|politic|election|war|conflict)\b/i, 'noticias politica atualidades mundo'],
    [/\b(tech|software|coding|developer|startup|gadget|iphone|android|gpu)\b/i, 'tecnologia programacao inovacao'],
    [/\b(game|gaming|gamer|minecraft|fortnite|playstation|xbox|steam)\b/i, 'jogos games entretenimento'],
    [/\b(finance|invest|stock|crypto|trading|money|bank|economy)\b/i, 'financas investimento dinheiro negocios'],
    [/\b(health|fitness|gym|diet|doctor|medical|wellness)\b/i, 'saude fitness medicina bem estar'],
    [/\b(food|cook|recipe|kitchen|restaurant)\b/i, 'culinaria receitas gastronomia'],
    [/\b(car|auto|motor|vehicle|electric)\b/i, 'carros automoveis motor'],
    [/\b(movie|film|cinema|hollywood|trailer)\b/i, 'cinema filmes entretenimento'],
    [/\b(music|song|album|concert|band)\b/i, 'musica entretenimento'],
    [/\b(sport|soccer|football|nba|match|goal)\b/i, 'esportes futebol'],
    [/\b(education|learn|course|tutorial|study)\b/i, 'educacao ensino cursos tutorial'],
    [/\b(real estate|property|house|mortgage)\b/i, 'imoveis casa investimento'],
    [/\b(beauty|makeup|skincare|fashion)\b/i, 'beleza moda estetica'],
  ];
  for (const [re, hint] of rules) {
    if (re.test(t)) chunks.push(hint);
  }
  return chunks.join(' ');
}

function wordSetFromCorpus(corpus: string): Set<string> {
  const words = normalizeText(corpus)
    .split(/\s+/)
    .map((w) => w.trim())
    .filter(Boolean);
  const set = new Set<string>();
  for (const w of words) {
    set.add(w);
    if (w.length === 2 && SHORT_TOKEN_SYNONYMS[w]) {
      for (const x of SHORT_TOKEN_SYNONYMS[w].split(/\s+/)) set.add(x);
    }
  }
  return set;
}

/** Quantas palavras significativas do nome do nicho aparecem no corpus (ajuda EN vs PT) */
function wordOverlapScore(corpusNorm: string, phrase: string): number {
  const c = wordSetFromCorpus(corpusNorm);
  let n = 0;
  for (const w of normalizeText(phrase).split(/\s+/)) {
    if (w.length < 3) continue;
    if (c.has(w)) n += 4;
  }
  return n;
}

type NamedCatalogEntry = { name: string; category?: string; description?: string };

function scoreNicheAgainstCorpus(corpus: string, n: NamedCatalogEntry): number {
  let s = tokenScore(corpus, n.name);
  if (n.category) s += tokenScore(corpus, n.category) * 0.5;
  const desc = typeof n.description === 'string' ? n.description : '';
  if (desc) s += tokenScore(corpus, desc) * 0.35;
  s += wordOverlapScore(corpus, n.name) * 1.2;
  if (n.category) s += wordOverlapScore(corpus, n.category) * 0.6;
  return s;
}

/** Correspondência direta pilar ↔ nome do nicho (substring, 3+ chars) */
function pillarDirectHit(corpus: string, nicheName: string): number {
  const cn = normalizeText(corpus);
  const nn = normalizeText(nicheName);
  let bonus = 0;
  for (const part of cn.split(/\s+/)) {
    if (part.length < 3) continue;
    if (nn.includes(part) || part.includes(nn)) bonus += 8;
  }
  return bonus;
}

/** Nicho/subnicho do catálogo que melhor se alinha ao título, pilares e títulos de amostra. */
export async function matchNicheSubnicheFromModel(
  channelTitle: string,
  pillars: Array<{ topic_label?: string }>,
  sampleTitles: string[]
): Promise<{ niche_id: number; subniche_id?: number; nicheName: string; subnicheName?: string } | null> {
  const titlesJoined = sampleTitles.slice(0, 12).join(' ');
  const cat = autoCategorizeChannel(channelTitle, titlesJoined);
  const pillarText = pillars.map((p) => (p.topic_label || '').trim()).join(' ');
  let baseCorpus = `${channelTitle} ${pillarText} ${titlesJoined}`;
  if (cat) baseCorpus += ` ${cat}`;
  const hints = expandDomainHints(baseCorpus);
  const corpus = `${baseCorpus} ${hints}`;

  const { niches } = await getNiches({ limit: 200, sort_by: 'score', order: 'desc' });
  if (!niches?.length) return null;

  let best: { niche: NicheWithScore; score: number } | null = null;
  for (const n of niches) {
    const id = typeof n.id === 'string' ? parseInt(n.id, 10) : Number(n.id);
    if (Number.isNaN(id)) continue;
    let s = scoreNicheAgainstCorpus(corpus, n);
    s += pillarDirectHit(`${pillarText} ${titlesJoined}`, n.name);
    if (!best || s > best.score) best = { niche: n, score: s };
  }

  const hasContext =
    pillars.some((p) => (p.topic_label || '').trim().length > 0) || sampleTitles.some((t) => t.trim().length > 0);

  if (!best) return null;

  if (best.score < 4 && hasContext) {
    for (const n of niches) {
      const nid = typeof n.id === 'string' ? parseInt(n.id, 10) : Number(n.id);
      if (Number.isNaN(nid)) continue;
      const extra = pillarDirectHit(corpus, n.name) + pillarDirectHit(baseCorpus, n.name) * 0.85;
      if (extra <= 0) continue;
      const s = scoreNicheAgainstCorpus(corpus, n) + extra;
      if (!best || s > best.score) best = { niche: n, score: s };
    }
  }

  /* Pilares isolados (ex.: uma palavra EN) vs nome do nicho */
  if (best.score < 2 && hasContext) {
    for (const p of pillars) {
      const label = (p.topic_label || '').trim();
      if (label.length < 2) continue;
      const pNorm = normalizeText(label);
      for (const n of niches) {
        const nid = typeof n.id === 'string' ? parseInt(n.id, 10) : Number(n.id);
        if (Number.isNaN(nid)) continue;
        const nn = normalizeText(n.name);
        if (nn.includes(pNorm) || pNorm.includes(nn)) {
          const s = 6 + scoreNicheAgainstCorpus(corpus, n);
          if (!best || s > best.score) best = { niche: n, score: s };
        }
      }
    }
  }

  if (best.score < 1) return null;

  const nicheId = typeof best.niche.id === 'string' ? parseInt(best.niche.id, 10) : Number(best.niche.id);
  if (Number.isNaN(nicheId)) return null;

  let subniche_id: number | undefined;
  let subnicheName: string | undefined;
  try {
    const { subniches } = await getSubnichesByNicheId(nicheId, { limit: 80 });
    let bestSub: { sn: SubnicheWithScore; score: number } | null = null;
    for (const sn of subniches || []) {
      const sid = typeof sn.id === 'string' ? parseInt(String(sn.id), 10) : Number(sn.id);
      if (Number.isNaN(sid)) continue;
      const s =
        scoreNicheAgainstCorpus(corpus, sn) +
        pillarDirectHit(`${pillarText} ${titlesJoined}`, sn.name);
      if (!bestSub || s > bestSub.score) bestSub = { sn, score: s };
    }
    if (bestSub && bestSub.score >= 1) {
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

  if (match) {
    try {
      await saveLaunchStateNiche(match.niche_id, match.subniche_id);
    } catch {
      /* updateLaunch já persistiu no launch; launch-state é redundante para exibição */
    }
  }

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
