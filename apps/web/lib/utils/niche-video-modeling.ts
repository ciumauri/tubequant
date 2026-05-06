/** Vídeos de referência ao modelar a partir de um canal (Dia 1 / outliers). */
export const NICHE_MODEL_VIDEO_COUNT_MIN = 6;
export const NICHE_MODEL_VIDEO_COUNT_MAX = 10;

/** Mínimo de favoritos de outlier exigido na validação (alinha com a modelagem). */
export const DAY1_OUTLIER_FAVORITES_REQUIRED = 6;

/**
 * Faixa de duração típica (segundos) com base no texto do nicho/subnicho (pt/en).
 * Usada para priorizar vídeos do Raio-X coerentes com o formato do nicho.
 */
export function getTargetDurationRangeForNicheNames(
  nicheName: string,
  subnicheName?: string
): { minSec: number; maxSec: number } {
  const s = [nicheName, subnicheName].filter(Boolean).join(' ').toLowerCase();
  if (/short|vertical|tiktok|reels|#shorts|\bshorts\b/.test(s)) {
    return { minSec: 15, maxSec: 120 };
  }
  if (/notíc|news|politic|jornal|breaking|últim|atualidad|headline/.test(s)) {
    return { minSec: 120, maxSec: 1200 };
  }
  if (/músic|music|band|lyric|clip|cover|song/.test(s)) {
    return { minSec: 90, maxSec: 600 };
  }
  if (/game|gaming|gameplay|stream|walkthrough|lets play/.test(s)) {
    return { minSec: 480, maxSec: 10800 };
  }
  if (/tutor|educa|curso|aprenda|teach|course|how to|aula|estud|academy/.test(s)) {
    return { minSec: 360, maxSec: 3600 };
  }
  if (/tech|review|unbox|gadget|smartphone|gpu|iphone|android phone/.test(s)) {
    return { minSec: 240, maxSec: 1800 };
  }
  if (/vlog|day in|rotina|lifestyle|morning routine|day in the life/.test(s)) {
    return { minSec: 300, maxSec: 1200 };
  }
  if (/medita|asmr|lo-fi|lofi|ambience|sleep|relax|white noise/.test(s)) {
    return { minSec: 600, maxSec: 14_400 };
  }
  if (
    /entertain|histór|history|story|narrat|document|true crime|mystery|compil|entertainment|film/.test(s)
  ) {
    return { minSec: 480, maxSec: 3600 };
  }
  return { minSec: 300, maxSec: 2400 };
}

type VideoWithMeta = { id: string; view_count?: number; duration_seconds?: number | null };

/**
 * Escolhe entre min e max vídeos: prioriza duração dentro da faixa e views altas; sem duração
 * entra como “neutro”; fora da faixa só preenche se faltar o mínimo.
 */
export function selectTopVideosForNicheModeling(
  videos: VideoWithMeta[],
  window: { minSec: number; maxSec: number },
  opts: { minCount: number; maxCount: number }
): VideoWithMeta[] {
  const { minCount, maxCount } = opts;
  const valid = videos.filter((v) => v.id);
  if (valid.length === 0) return [];

  const inRange: VideoWithMeta[] = [];
  const unknown: VideoWithMeta[] = [];
  const outRange: VideoWithMeta[] = [];
  for (const v of valid) {
    const d = v.duration_seconds;
    if (d == null || d <= 0) {
      unknown.push(v);
    } else if (d >= window.minSec && d <= window.maxSec) {
      inRange.push(v);
    } else {
      outRange.push(v);
    }
  }
  const byViews = (a: VideoWithMeta, b: VideoWithMeta) =>
    (Number(b.view_count) || 0) - (Number(a.view_count) || 0);
  inRange.sort(byViews);
  unknown.sort(byViews);
  outRange.sort(byViews);
  const ordered = [...inRange, ...unknown, ...outRange];
  const seen = new Set<string>();
  const pick: VideoWithMeta[] = [];
  for (const v of ordered) {
    if (pick.length >= maxCount) break;
    if (seen.has(v.id)) continue;
    seen.add(v.id);
    pick.push(v);
  }
  if (valid.length < minCount) {
    return pick.slice(0, Math.min(maxCount, valid.length));
  }
  return pick;
}
