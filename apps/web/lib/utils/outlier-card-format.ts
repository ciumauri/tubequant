/** Formatação de métricas nos cards de outlier (estilo concorrente). */

import { t } from '@/lib/i18n/translate';

const CONTENT_LANGUAGE_LABEL_KEYS: Record<string, string> = {
  en: 'pages.channelDiscovery.filterLangEn',
  es: 'pages.channelDiscovery.filterLangEs',
  ja: 'pages.channelDiscovery.filterLangJa',
  ru: 'pages.channelDiscovery.filterLangRu',
  ar: 'pages.channelDiscovery.filterLangAr',
  id: 'pages.channelDiscovery.filterLangId',
  ko: 'pages.channelDiscovery.filterLangKo',
  bn: 'pages.channelDiscovery.filterLangBn',
  pt: 'pages.channelDiscovery.filterLangPt',
};

const CONTENT_LANGUAGE_FALLBACK: Record<string, string> = {
  en: 'English',
  es: 'Spanish',
  ja: 'Japanese',
  ru: 'Russian',
  ar: 'Arabic',
  id: 'Indonesian',
  ko: 'Korean',
  bn: 'Bengali',
  pt: 'Portuguese',
};

/** Nome legível do idioma para badge no thumbnail (ex.: English, Português). */
export function formatContentLanguageLabel(code: string | null | undefined): string | null {
  const raw = (code || '').trim().toLowerCase();
  if (!raw) return null;
  const base = raw.split('-')[0];
  const key = CONTENT_LANGUAGE_LABEL_KEYS[base];
  if (key) return t(key, CONTENT_LANGUAGE_FALLBACK[base] ?? base);
  if (base.length === 2) return base.toUpperCase();
  return null;
}

export function formatVideoDuration(seconds: number | null | undefined): string | null {
  if (seconds == null || !Number.isFinite(seconds) || seconds <= 0) return null;
  const total = Math.floor(seconds);
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = total % 60;
  if (h > 0) {
    return `${h}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
  }
  return `${m}:${String(s).padStart(2, '0')}`;
}

/** Ex.: 357.7K, 1.2M */
export function formatOutlierCompactNumber(n: number): string {
  if (!Number.isFinite(n)) return '0';
  if (n >= 1_000_000) {
    const v = n / 1_000_000;
    return `${v >= 10 ? v.toFixed(0) : v.toFixed(1).replace(/\.0$/, '')}M`;
  }
  if (n >= 1000) {
    const v = n / 1000;
    return `${v >= 100 ? v.toFixed(0) : v.toFixed(1).replace(/\.0$/, '')}K`;
  }
  return String(Math.round(n));
}

export function formatSubscribersCount(n: number): string {
  return formatOutlierCompactNumber(n);
}

/** Estimativa USD para badge verde no thumb (heurística). */
export function estimateRevenueBadge(views: number | null | undefined): string | null {
  if (views == null || views < 10_000) return null;
  const usd = (views / 1000) * 3.5;
  if (usd >= 1000) return `~$${Math.round(usd / 1000)}K`;
  if (usd >= 100) return `~$${Math.round(usd / 100) * 100}`;
  return `~$${Math.max(1, Math.round(usd))}`;
}

export function formatPublishedRelative(
  iso: string | null | undefined,
  locale: string,
): string | null {
  if (!iso) return null;
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return null;
  const rtf = new Intl.RelativeTimeFormat(
    locale === 'pt-BR' ? 'pt-BR' : locale === 'es' ? 'es' : 'en',
    { numeric: 'auto' },
  );
  const diffSec = Math.round((d.getTime() - Date.now()) / 1000);
  const abs = Math.abs(diffSec);
  if (abs < 60) return rtf.format(Math.round(diffSec), 'second');
  if (abs < 3600) return rtf.format(Math.round(diffSec / 60), 'minute');
  if (abs < 86400 * 28) return rtf.format(Math.round(diffSec / 86400), 'day');
  if (abs < 86400 * 365) return rtf.format(Math.round(diffSec / (86400 * 30)), 'month');
  return rtf.format(Math.round(diffSec / (86400 * 365)), 'year');
}

export function channelDisplayHandle(channelTitle: string | null, channelId: string | null): string {
  const raw = (channelTitle || '').trim();
  if (raw.startsWith('@')) return raw;
  const slug = raw
    .replace(/\s+/g, '')
    .replace(/[^a-zA-Z0-9._\u00C0-\u024F-]/g, '')
    .slice(0, 28);
  if (slug) return `@${slug}`;
  if (channelId) return `@${channelId.slice(0, 12)}`;
  return '—';
}

export function multiplierPillClass(mult: number): string {
  if (mult >= 10) return 'bg-red-500 text-white';
  if (mult >= 5) return 'bg-violet-600 text-white';
  if (mult >= 2) return 'bg-blue-600 text-white';
  return 'bg-zinc-600 text-white';
}
