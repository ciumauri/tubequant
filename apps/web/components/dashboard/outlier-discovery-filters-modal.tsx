'use client';

import { useCallback, useEffect, useState } from 'react';
import {
  Filter,
  LayoutGrid,
  Save,
  SlidersHorizontal,
  Trash2,
  Info,
} from 'lucide-react';

import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Switch } from '@/components/ui/switch';
import { Dialog, DialogContent, DialogFooter } from '@/components/ui/dialog';
import { cn } from '@/lib/utils';
import { useLocale } from '@/lib/contexts/locale-context';
import { t } from '@/lib/i18n/translate';
import { YOUTUBE_REGION_ISO_CODES } from '@/lib/youtube-region-codes';
import { DISCOVERY_FILTER_LANGUAGES } from '@/lib/discovery-filter-categories';
import { translateNicheName } from '@/lib/i18n/translate';
import type { SavedOutlierSearch } from '@/lib/outlier-saved-searches';
import type { IndexedVideoSortBy } from '@/lib/api/discovery';

export type OutlierRecency = 'all_time' | 'year' | '6months' | '3months' | 'month';
export type OutlierContentType = 'all' | 'video' | 'short';
export type OutlierAuthenticity = 'all' | 'high' | 'general' | 'low';
export type OutlierModalTab = 'filters' | 'categories' | 'saved';

export type OutlierFiltersDraft = {
  sortBy: IndexedVideoSortBy;
  searchBy: 'topic' | 'title_pattern';
  minSubs: number;
  maxSubs: string;
  viewsMin: string;
  viewsMax: string;
  multMin: string;
  multMax: string;
  feedMinZ: string;
  feedDays: string;
  recency: OutlierRecency;
  contentType: OutlierContentType;
  durationMin: string;
  durationMax: string;
  region: string;
  excludeMusic: boolean;
  monetizationOnly: boolean;
  facelessOnly: boolean;
  revenueFrom: string;
  revenueTo: string;
  rpmFrom: string;
  rpmTo: string;
  languages: string[];
  authenticity: OutlierAuthenticity;
  excludeKeywords: string;
  selectedCategories: string[];
};

export const OUTLIER_FILTER_DEFAULTS: OutlierFiltersDraft = {
  sortBy: 'z_score',
  searchBy: 'topic',
  minSubs: 0,
  maxSubs: '',
  viewsMin: '',
  viewsMax: '',
  multMin: '',
  multMax: '',
  feedMinZ: '',
  feedDays: '',
  recency: 'all_time',
  contentType: 'all',
  durationMin: '',
  durationMax: '',
  region: '',
  excludeMusic: false,
  monetizationOnly: false,
  facelessOnly: false,
  revenueFrom: '',
  revenueTo: '',
  rpmFrom: '',
  rpmTo: '',
  languages: [],
  authenticity: 'all',
  excludeKeywords: '',
  selectedCategories: [],
};

function sanitizeDigits(raw: string, maxLen = 14): string {
  return raw.replace(/\D/g, '').slice(0, maxLen);
}

function sanitizeDecimalInput(raw: string, maxLen = 12): string {
  let s = raw.replace(/[^\d.,]/g, '');
  if (!s) return '';
  s = s.replace(',', '.');
  const firstDot = s.indexOf('.');
  if (firstDot === -1) return s.replace(/\D/g, '').slice(0, maxLen);
  const intPart = s.slice(0, firstDot).replace(/\D/g, '');
  const frac = s
    .slice(firstDot + 1)
    .replace(/\D/g, '')
    .slice(0, 4);
  if (firstDot === s.length - 1 && !frac) return `${intPart}.`.slice(0, maxLen + 1);
  return (frac ? `${intPart}.${frac}` : intPart).slice(0, maxLen);
}

const selectFieldClass =
  'flex h-10 w-full rounded-lg border border-border bg-surface px-3 text-sm text-foreground ring-offset-background focus:outline-none focus:ring-2 focus:ring-ring focus:ring-offset-2';

function SectionTitle({ children }: { children: React.ReactNode }) {
  return (
    <div className="relative my-5">
      <div className="absolute inset-0 flex items-center" aria-hidden>
        <div className="w-full border-t border-border" />
      </div>
      <div className="relative flex justify-center">
        <span className="bg-surface-raised px-3 text-xs font-medium uppercase tracking-wide text-muted-foreground">
          {children}
        </span>
      </div>
    </div>
  );
}

function RangePair({
  label,
  from,
  to,
  onFrom,
  onTo,
  fromPlaceholder,
  toPlaceholder,
  inputMode = 'numeric',
}: {
  label: string;
  from: string;
  to: string;
  onFrom: (v: string) => void;
  onTo: (v: string) => void;
  fromPlaceholder?: string;
  toPlaceholder?: string;
  inputMode?: 'numeric' | 'decimal';
}) {
  const onChangeFrom =
    inputMode === 'decimal'
      ? (e: React.ChangeEvent<HTMLInputElement>) => onFrom(sanitizeDecimalInput(e.target.value))
      : (e: React.ChangeEvent<HTMLInputElement>) => onFrom(sanitizeDigits(e.target.value));
  const onChangeTo =
    inputMode === 'decimal'
      ? (e: React.ChangeEvent<HTMLInputElement>) => onTo(sanitizeDecimalInput(e.target.value))
      : (e: React.ChangeEvent<HTMLInputElement>) => onTo(sanitizeDigits(e.target.value));

  return (
    <div>
      <p className="mb-2 text-sm font-medium text-foreground">{label}</p>
      <div className="grid grid-cols-[1fr_auto_1fr] items-center gap-2">
        <div>
          <span className="mb-1 block text-xs text-muted-foreground">
            {t('pages.channelDiscovery.outliersRangeFrom', 'De')}
          </span>
          <Input
            type="text"
            inputMode={inputMode === 'decimal' ? 'decimal' : 'numeric'}
            autoComplete="off"
            value={from}
            onChange={onChangeFrom}
            placeholder={fromPlaceholder}
          />
        </div>
        <span className="mt-5 text-muted-foreground">—</span>
        <div>
          <span className="mb-1 block text-xs text-muted-foreground">
            {t('pages.channelDiscovery.outliersRangeTo', 'Até')}
          </span>
          <Input
            type="text"
            inputMode={inputMode === 'decimal' ? 'decimal' : 'numeric'}
            autoComplete="off"
            value={to}
            onChange={onChangeTo}
            placeholder={toPlaceholder}
          />
        </div>
      </div>
    </div>
  );
}

/** Nicho do sistema (mesma fonte que a aba Nichos em Descoberta de Canais). */
export type SystemNicheFilterOption = {
  id: string;
  name: string;
  category?: string;
  subnicheNames?: string[];
};

export function categoryKeywordsFromSelection(
  selectedIds: string[],
  systemNiches: SystemNicheFilterOption[],
): string[] {
  const keys = new Set<string>();
  for (const id of selectedIds) {
    const niche = systemNiches.find((n) => n.id === id);
    if (!niche) continue;
    const name = niche.name.trim();
    if (name) keys.add(name);
    const cat = niche.category?.trim();
    if (cat) keys.add(cat);
    for (const sub of niche.subnicheNames ?? []) {
      const s = sub.trim();
      if (s) keys.add(s);
    }
  }
  return [...keys];
}

type OutlierDiscoveryFiltersModalProps = {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  draft: OutlierFiltersDraft;
  onDraftChange: (draft: OutlierFiltersDraft) => void;
  /** @deprecated Busca rápida fica na página; mantido só por compat. */
  query?: string;
  onQueryChange?: (q: string) => void;
  onApply: () => void;
  onClearAll: () => void;
  onSaveSearch: () => void;
  loading?: boolean;
  indexCountryCounts: Record<string, number>;
  indexTotalVideos: number | null;
  savedSearches: SavedOutlierSearch[];
  onLoadSaved: (entry: SavedOutlierSearch) => void;
  onDeleteSaved: (id: string) => void;
  systemNiches: SystemNicheFilterOption[];
  nichesLoading?: boolean;
};

export function OutlierDiscoveryFiltersModal({
  open,
  onOpenChange,
  draft,
  onDraftChange,
  query = '',
  onQueryChange,
  onApply,
  onClearAll,
  onSaveSearch,
  loading = false,
  indexCountryCounts,
  indexTotalVideos,
  savedSearches,
  onLoadSaved,
  onDeleteSaved,
  systemNiches,
  nichesLoading = false,
}: OutlierDiscoveryFiltersModalProps) {
  const { locale } = useLocale();
  const [tab, setTab] = useState<OutlierModalTab>('filters');

  useEffect(() => {
    if (open) setTab('filters');
  }, [open]);

  const formatRegionIndexParen = (n: number) =>
    t('pages.channelDiscovery.regionIndexParen', '({{count}} no índice)').replace(
      '{{count}}',
      new Intl.NumberFormat(locale === 'pt-BR' ? 'pt-BR' : locale === 'es' ? 'es' : 'en-US').format(
        n,
      ),
    );

  const patch = useCallback(
    (partial: Partial<OutlierFiltersDraft>) => onDraftChange({ ...draft, ...partial }),
    [draft, onDraftChange],
  );

  const recencyOptions: { value: OutlierRecency; label: string }[] = [
    { value: 'all_time', label: t('pages.channelDiscovery.outliersRecencyAll', 'Qualquer data') },
    { value: 'year', label: t('pages.channelDiscovery.outliersRecencyYear', 'Último ano') },
    { value: '6months', label: t('pages.channelDiscovery.outliersRecency6m', '6 meses') },
    { value: '3months', label: t('pages.channelDiscovery.outliersRecency3m', '3 meses') },
    { value: 'month', label: t('pages.channelDiscovery.outliersRecencyMonth', 'Último mês') },
  ];

  const sortOptions: { value: IndexedVideoSortBy; label: string }[] = [
    { value: 'z_score', label: t('pages.channelDiscovery.filterSortZ', 'Raridade (Z-score)') },
    { value: 'multiplier', label: t('pages.channelDiscovery.filterSortMultiplier', 'Multiplicador') },
    { value: 'views', label: t('pages.channelDiscovery.filterSortViews', 'Views') },
    { value: 'published_at', label: t('pages.channelDiscovery.filterSortUploaded', 'Publicado') },
    { value: 'revenue', label: t('pages.channelDiscovery.filterSortRevenue', 'Receita (est.)') },
    { value: 'rpm', label: t('pages.channelDiscovery.filterSortRpm', 'RPM (est.)') },
  ];

  const toggleCategory = (id: string) => {
    const has = draft.selectedCategories.includes(id);
    patch({
      selectedCategories: has
        ? draft.selectedCategories.filter((c) => c !== id)
        : [...draft.selectedCategories, id],
    });
  };

  const toggleLanguage = (code: string) => {
    const has = draft.languages.includes(code);
    patch({
      languages: has ? draft.languages.filter((l) => l !== code) : [...draft.languages, code],
    });
  };

  const sidebarBtn = (id: OutlierModalTab, icon: React.ReactNode, label: string) => (
    <button
      type="button"
      className={cn(
        'flex w-full items-center gap-2 rounded-lg px-3 py-2.5 text-left text-sm font-medium transition-colors',
        tab === id ? 'bg-muted text-foreground' : 'text-muted-foreground hover:bg-muted/50 hover:text-foreground',
      )}
      onClick={() => setTab(id)}
    >
      {icon}
      {label}
    </button>
  );

  return (
    <Dialog
      open={open}
      onOpenChange={onOpenChange}
      className="flex h-[min(92vh,860px)] w-full max-w-4xl flex-col overflow-hidden p-0"
      preventCloseOnLoading={loading}
      loading={loading}
    >
      <div className="flex min-h-0 flex-1 flex-col">
        <div className="flex min-h-0 flex-1 overflow-hidden">
          <aside className="flex w-44 shrink-0 flex-col border-r border-border bg-surface/50 p-3">
            {sidebarBtn(
              'filters',
              <SlidersHorizontal className="size-4" aria-hidden />,
              t('pages.channelDiscovery.filterTabFilters', 'Filtros'),
            )}
            {sidebarBtn(
              'categories',
              <LayoutGrid className="size-4" aria-hidden />,
              t('pages.channelDiscovery.filterTabCategories', 'Categorias'),
            )}
            {sidebarBtn(
              'saved',
              <Save className="size-4" aria-hidden />,
              t('pages.channelDiscovery.filterTabSaved', 'Salvas'),
            )}
          </aside>

          <DialogContent className="flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden px-5 py-3">
            <div className="min-h-0 flex-1 overflow-y-auto">
            {tab === 'filters' && (
              <div className="space-y-1 pb-4">
                <div className="grid gap-4 sm:grid-cols-2">
                  <div>
                    <label className="mb-2 block text-sm font-medium text-foreground">
                      {t('pages.channelDiscovery.filterSortBy', 'Ordenar por')}
                    </label>
                    <select
                      className={selectFieldClass}
                      value={draft.sortBy}
                      onChange={(e) => patch({ sortBy: e.target.value as IndexedVideoSortBy })}
                    >
                      {sortOptions.map((o) => (
                        <option key={o.value} value={o.value}>
                          {o.label}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="mb-2 block text-sm font-medium text-foreground">
                      {t('pages.channelDiscovery.filterSearchBy', 'Buscar por')}
                    </label>
                    <div className="flex rounded-lg border border-border bg-muted/30 p-1">
                      {(['topic', 'title_pattern'] as const).map((v) => (
                        <button
                          key={v}
                          type="button"
                          className={cn(
                            'flex-1 rounded-md px-2 py-1.5 text-xs font-medium',
                            draft.searchBy === v
                              ? 'bg-surface text-foreground shadow-sm'
                              : 'text-muted-foreground',
                          )}
                          onClick={() => patch({ searchBy: v })}
                        >
                          {v === 'topic'
                            ? t('pages.channelDiscovery.filterSearchTopic', 'Tópico')
                            : t('pages.channelDiscovery.filterSearchTitle', 'Padrão no título')}
                        </button>
                      ))}
                    </div>
                  </div>
                </div>

                <div className="mt-4">
                  <label className="mb-2 block text-sm font-medium text-foreground">
                    {t('pages.channelDiscovery.outliersFilterRecency', 'Publicado (período)')}
                  </label>
                  <div className="flex flex-wrap gap-1 rounded-lg border border-border bg-muted/30 p-1">
                    {recencyOptions.map((opt) => (
                      <button
                        key={opt.value}
                        type="button"
                        className={cn(
                          'rounded-md px-2.5 py-1.5 text-xs font-medium',
                          draft.recency === opt.value
                            ? 'bg-surface text-foreground shadow-sm'
                            : 'text-muted-foreground hover:text-foreground',
                        )}
                        onClick={() => patch({ recency: opt.value })}
                      >
                        {opt.label}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="mt-4">
                  <label className="mb-2 block text-sm font-medium text-foreground">
                    {t('pages.channelDiscovery.filterLanguage', 'Idioma')}
                  </label>
                  <p className="mb-2 text-xs text-muted-foreground">
                    {t(
                      'pages.channelDiscovery.filterLanguageHint',
                      'Marque um ou mais idiomas (metadado YouTube + título). Deixe vazio para ver todos.',
                    )}
                  </p>
                  <div className="mb-2 flex flex-wrap gap-2">
                    <button
                      type="button"
                      className={cn(
                        'rounded-md border px-2 py-1 text-xs font-medium',
                        draft.languages.length === 0
                          ? 'border-brand bg-brand/10 text-foreground'
                          : 'border-border text-muted-foreground hover:text-foreground',
                      )}
                      onClick={() => patch({ languages: [] })}
                    >
                      {t('pages.channelDiscovery.filterLangAll', 'Todos os idiomas')}
                    </button>
                  </div>
                  <div className="flex max-h-48 flex-wrap gap-2 overflow-y-auto rounded-lg border border-border p-2">
                    {DISCOVERY_FILTER_LANGUAGES.map((lang) => (
                      <button
                        key={lang.code}
                        type="button"
                        className={cn(
                          'rounded-md border px-2 py-1 text-xs',
                          draft.languages.includes(lang.code)
                            ? 'border-brand bg-brand/10 text-foreground'
                            : 'border-border text-muted-foreground',
                        )}
                        onClick={() => toggleLanguage(lang.code)}
                      >
                        {t(lang.labelKey, lang.code)}
                      </button>
                    ))}
                  </div>
                </div>

                <SectionTitle>{t('pages.channelDiscovery.filterSectionMonetization', 'Monetização')}</SectionTitle>

                <div className="flex items-start justify-between gap-3 rounded-lg border border-border p-3">
                  <div>
                    <p className="flex items-center gap-1.5 text-sm font-medium text-foreground">
                      {t('pages.channelDiscovery.filterMonetization', 'Monetização (estimada)')}
                      <Info
                        className="h-3.5 w-3.5 shrink-0 text-muted-foreground"
                        aria-hidden
                        title={t(
                          'pages.channelDiscovery.filterMonetizationHint',
                          'Confiança estimada ≥ 40%. Não indica aprovação no YouTube Partner Program.',
                        )}
                      />
                    </p>
                    <p className="text-xs text-muted-foreground">
                      {t(
                        'pages.channelDiscovery.filterMonetizationHint',
                        'Confiança estimada ≥ 40%. Não indica aprovação no YouTube Partner Program.',
                      )}
                    </p>
                  </div>
                  <Switch
                    checked={draft.monetizationOnly}
                    onCheckedChange={(v) => patch({ monetizationOnly: v })}
                  />
                </div>

                <div className="mt-4 space-y-4">
                  <RangePair
                    label={t('pages.channelDiscovery.filterRevenue', 'Receita (USD est.)')}
                    from={draft.revenueFrom}
                    to={draft.revenueTo}
                    onFrom={(v) => patch({ revenueFrom: v })}
                    onTo={(v) => patch({ revenueTo: v })}
                    fromPlaceholder={t('pages.channelDiscovery.filterMinRevenue', 'Mín. receita')}
                    toPlaceholder={t('pages.channelDiscovery.filterMaxRevenue', 'Máx. receita')}
                    inputMode="decimal"
                  />
                  <RangePair
                    label={t('pages.channelDiscovery.filterRpm', 'RPM (USD est.)')}
                    from={draft.rpmFrom}
                    to={draft.rpmTo}
                    onFrom={(v) => patch({ rpmFrom: v })}
                    onTo={(v) => patch({ rpmTo: v })}
                    fromPlaceholder={t('pages.channelDiscovery.filterMinRpm', 'Mín. RPM')}
                    toPlaceholder={t('pages.channelDiscovery.filterMaxRpm', 'Máx. RPM')}
                    inputMode="decimal"
                  />
                </div>

                <SectionTitle>{t('pages.channelDiscovery.outliersSectionAudience', 'Audiência')}</SectionTitle>
                <RangePair
                  label={t('pages.channelDiscovery.outliersFilterMinSubs', 'Mín. inscritos do canal')}
                  from={draft.minSubs > 0 ? String(draft.minSubs) : ''}
                  to={draft.maxSubs}
                  onFrom={(v) => {
                    const d = sanitizeDigits(v);
                    patch({ minSubs: d === '' ? 0 : Number.parseInt(d, 10) });
                  }}
                  onTo={(v) => patch({ maxSubs: v })}
                  fromPlaceholder={t('pages.channelDiscovery.outliersOptional', 'Opcional')}
                  toPlaceholder={t('pages.channelDiscovery.outliersOptional', 'Opcional')}
                />

                <SectionTitle>{t('pages.channelDiscovery.outliersSectionPerformance', 'Desempenho')}</SectionTitle>
                <div className="space-y-4">
                  <RangePair
                    label={t('pages.channelDiscovery.outliersFilterMinViews', 'Views do vídeo')}
                    from={draft.viewsMin}
                    to={draft.viewsMax}
                    onFrom={(v) => patch({ viewsMin: v })}
                    onTo={(v) => patch({ viewsMax: v })}
                    toPlaceholder={t('pages.channelDiscovery.outliersOptional', 'Opcional')}
                  />
                  <RangePair
                    label={t(
                      'pages.channelDiscovery.outliersFilterOutlierScore',
                      'Pontuação de outlier (views ÷ média do canal)',
                    )}
                    from={draft.multMin}
                    to={draft.multMax}
                    onFrom={(v) => patch({ multMin: v })}
                    onTo={(v) => patch({ multMax: v })}
                    fromPlaceholder={t('pages.channelDiscovery.outliersMultPlaceholder', 'ex.: 1.5')}
                    toPlaceholder={t('pages.channelDiscovery.outliersOptional', 'Opcional')}
                    inputMode="decimal"
                  />
                  <p className="text-xs text-muted-foreground">
                    {t(
                      'pages.channelDiscovery.outliersFilterOutlierScoreHint',
                      'Descubra se um vídeo está tendo um desempenho superior à média do canal (dados públicos do YouTube).',
                    )}
                  </p>
                  <div className="grid gap-3 sm:grid-cols-2">
                    <div>
                      <label className="mb-2 block text-sm font-medium text-foreground">
                        {t('pages.channelDiscovery.feedMinZLabel', 'Z-score mínimo')}
                      </label>
                      <Input
                        type="text"
                        inputMode="decimal"
                        value={draft.feedMinZ}
                        onChange={(e) => patch({ feedMinZ: sanitizeDecimalInput(e.target.value) })}
                        placeholder={t('pages.channelDiscovery.feedMinZPlaceholder', '0 = sem filtro')}
                      />
                    </div>
                    <div>
                      <label className="mb-2 block text-sm font-medium text-foreground">
                        {t('pages.channelDiscovery.feedDaysLabel', 'Entrou no índice há (dias)')}
                      </label>
                      <Input
                        type="text"
                        inputMode="decimal"
                        value={draft.feedDays}
                        onChange={(e) => patch({ feedDays: sanitizeDecimalInput(e.target.value) })}
                        placeholder={t('pages.channelDiscovery.feedDaysPlaceholder', 'Vazio = sem filtro')}
                      />
                    </div>
                  </div>
                </div>

                <SectionTitle>{t('pages.channelDiscovery.outliersSectionContent', 'Conteúdo')}</SectionTitle>
                <div className="space-y-4">
                  <div className="flex items-start justify-between gap-3 rounded-lg border border-border p-3">
                    <div>
                      <p className="flex items-center gap-1.5 text-sm font-medium text-foreground">
                        {t('pages.channelDiscovery.filterFaceless', 'Faceless (estimado)')}
                        <Info
                          className="h-3.5 w-3.5 shrink-0 text-muted-foreground"
                          aria-hidden
                          title={t(
                            'pages.channelDiscovery.filterFacelessHint',
                            'Probabilidade estimada ≥ 35%. Sinais de vlog/podcast reduzem o score.',
                          )}
                        />
                      </p>
                      <p className="text-xs text-muted-foreground">
                        {t(
                          'pages.channelDiscovery.filterFacelessHint',
                          'Probabilidade estimada ≥ 35%. Sinais de vlog/podcast reduzem o score.',
                        )}
                      </p>
                    </div>
                    <Switch
                      checked={draft.facelessOnly}
                      onCheckedChange={(v) => patch({ facelessOnly: v })}
                    />
                  </div>

                  <div className="grid gap-3 sm:grid-cols-2">
                    <div>
                      <label className="mb-2 block text-sm font-medium text-foreground">
                        {t('pages.channelDiscovery.filterType', 'Tipo')}
                      </label>
                      <select
                        className={selectFieldClass}
                        value={draft.contentType}
                        onChange={(e) =>
                          patch({ contentType: e.target.value as OutlierContentType })
                        }
                      >
                        <option value="all">{t('pages.channelDiscovery.outliersContentAll', 'Todos')}</option>
                        <option value="video">
                          {t('pages.channelDiscovery.outliersContentVideo', 'Só vídeos longos')}
                        </option>
                        <option value="short">
                          {t('pages.channelDiscovery.outliersContentShort', 'Só Shorts')}
                        </option>
                      </select>
                    </div>
                    <div>
                      <label className="mb-2 block text-sm font-medium text-foreground">
                        {t('pages.channelDiscovery.outliersFilterRegion', 'País do canal')}
                      </label>
                      <select
                        className={selectFieldClass}
                        value={draft.region}
                        onChange={(e) => patch({ region: e.target.value })}
                      >
                        {YOUTUBE_REGION_ISO_CODES.map((code) => {
                          const cnt = indexCountryCounts[code];
                          const regionLabel = t(`regions.${code}`, code);
                          const countSuffix =
                            cnt != null && cnt > 0 ? ` ${formatRegionIndexParen(cnt)}` : '';
                          return (
                            <option key={code} value={code}>
                              {code} - {regionLabel}
                              {countSuffix}
                            </option>
                          );
                        })}
                        <option value="">
                          {indexTotalVideos != null && indexTotalVideos >= 0
                            ? `${t('pages.channelDiscovery.outliersRegionAll', 'Todos (índice completo)')} ${formatRegionIndexParen(indexTotalVideos)}`
                            : t('pages.channelDiscovery.outliersRegionAll', 'Todos (índice completo)')}
                        </option>
                      </select>
                    </div>
                  </div>

                  <RangePair
                    label={t('pages.channelDiscovery.outliersFilterDuration', 'Duração (minutos)')}
                    from={draft.durationMin}
                    to={draft.durationMax}
                    onFrom={(v) => patch({ durationMin: v })}
                    onTo={(v) => patch({ durationMax: v })}
                    fromPlaceholder={
                      draft.contentType === 'video'
                        ? t('pages.channelDiscovery.outliersDurationMinDefault', '1 (longos)')
                        : t('pages.channelDiscovery.outliersOptional', 'Opcional')
                    }
                    toPlaceholder={t('pages.channelDiscovery.outliersOptional', 'Opcional')}
                    inputMode="decimal"
                  />

                  <div>
                    <label className="mb-2 flex items-center gap-1 text-sm font-medium text-foreground">
                      {t('pages.channelDiscovery.filterAuthenticity', 'Autenticidade do conteúdo')}
                      <Info className="size-3.5 text-muted-foreground" aria-hidden />
                    </label>
                    <select
                      className={selectFieldClass}
                      value={draft.authenticity}
                      onChange={(e) =>
                        patch({ authenticity: e.target.value as OutlierAuthenticity })
                      }
                    >
                      <option value="all">{t('pages.channelDiscovery.filterAuthAll', 'Todos')}</option>
                      <option value="high">{t('pages.channelDiscovery.filterAuthHigh', 'Alta')}</option>
                      <option value="general">
                        {t('pages.channelDiscovery.filterAuthGeneral', 'Geral')}
                      </option>
                      <option value="low">{t('pages.channelDiscovery.filterAuthLow', 'Baixa')}</option>
                    </select>
                  </div>

                  <label className="flex cursor-pointer items-start gap-2">
                    <input
                      type="checkbox"
                      className="mt-1 size-4 rounded border border-border accent-primary"
                      checked={draft.excludeMusic}
                      onChange={(e) => patch({ excludeMusic: e.target.checked })}
                    />
                    <span className="text-sm text-foreground">
                      {t(
                        'pages.channelDiscovery.outliersExcludeMusic',
                        'Excluir vídeos musicais (categoria Música e canais Topic)',
                      )}
                    </span>
                  </label>
                </div>

                <SectionTitle>{t('pages.channelDiscovery.filterSectionAdvanced', 'Avançado')}</SectionTitle>
                <div>
                  <label className="mb-2 flex items-center gap-1 text-sm font-medium text-foreground">
                    {t('pages.channelDiscovery.filterExcludedCategories', 'Categorias excluídas')}
                    <Info className="size-3.5 text-muted-foreground" aria-hidden />
                  </label>
                  <Input
                    placeholder={t(
                      'pages.channelDiscovery.filterExcludedPlaceholder',
                      'Insira palavras-chave aqui (separadas por vírgula)',
                    )}
                    value={draft.excludeKeywords}
                    onChange={(e) => patch({ excludeKeywords: e.target.value })}
                  />
                </div>
              </div>
            )}

            {tab === 'categories' && (
              <div className="min-h-full pb-4">
                <p className="mb-4 text-sm text-muted-foreground">
                  {t(
                    'pages.channelDiscovery.filterCategoriesHint',
                    'Nichos do sistema — filtra vídeos cujo título contenha o nome do nicho ou subnicho selecionado.',
                  )}
                </p>
                {nichesLoading ? (
                  <div className="flex items-center gap-2 py-8 text-muted-foreground">
                    <span className="size-5 animate-spin rounded-full border-2 border-brand border-t-transparent" />
                    {t('pages.channelDiscovery.loadingNiches', 'Carregando nichos...')}
                  </div>
                ) : systemNiches.length === 0 ? (
                  <p className="py-4 text-sm text-muted-foreground">
                    {t(
                      'pages.channelDiscovery.noNichesFromDb',
                      'Nenhum nicho encontrado no sistema.',
                    )}
                  </p>
                ) : (
                  <div className="grid gap-2 sm:grid-cols-2">
                    {systemNiches.map((niche) => {
                      const selected = draft.selectedCategories.includes(niche.id);
                      return (
                        <button
                          key={niche.id}
                          type="button"
                          className={cn(
                            'rounded-xl border px-4 py-3 text-left text-sm font-medium transition-colors',
                            selected
                              ? 'border-brand bg-brand/10 text-foreground'
                              : 'border-border bg-surface hover:border-muted-foreground/40',
                          )}
                          onClick={() => toggleCategory(niche.id)}
                        >
                          <span className="block">{translateNicheName(niche.name)}</span>
                          {niche.category ? (
                            <span className="mt-0.5 block text-xs font-normal text-muted-foreground">
                              {niche.category}
                            </span>
                          ) : null}
                        </button>
                      );
                    })}
                  </div>
                )}
              </div>
            )}

            {tab === 'saved' && (
              <div className="min-h-full pb-4">
                <h3 className="mb-3 text-base font-semibold text-foreground">
                  {t('pages.channelDiscovery.filterSavedTitle', 'Buscas salvas')}
                </h3>
                {savedSearches.length === 0 ? (
                  <div className="rounded-lg border border-brand/30 bg-brand/5 p-4 text-sm text-muted-foreground">
                    {t(
                      'pages.channelDiscovery.filterSavedEmpty',
                      'Para salvar buscas, pesquise ou adicione filtros e clique em Salvar busca.',
                    )}
                  </div>
                ) : (
                  <ul className="space-y-2">
                    {savedSearches.map((s) => (
                      <li
                        key={s.id}
                        className="flex items-center justify-between gap-2 rounded-lg border border-border p-3"
                      >
                        <button
                          type="button"
                          className="min-w-0 flex-1 text-left text-sm font-medium text-foreground hover:underline"
                          onClick={() => {
                            onLoadSaved(s);
                            setTab('filters');
                          }}
                        >
                          {s.name}
                          {s.query ? (
                            <span className="mt-0.5 block truncate text-xs font-normal text-muted-foreground">
                              {s.query}
                            </span>
                          ) : null}
                        </button>
                        <button
                          type="button"
                          className="shrink-0 rounded p-1.5 text-muted-foreground hover:bg-muted hover:text-destructive"
                          onClick={() => onDeleteSaved(s.id)}
                          aria-label={t('common.delete', 'Excluir')}
                        >
                          <Trash2 className="size-4" />
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            )}
            </div>
          </DialogContent>
        </div>

        <DialogFooter className="mt-0 shrink-0 flex-row flex-wrap items-center justify-between gap-2 border-t border-border px-5 py-4">
          <Button type="button" variant="outline" onClick={onClearAll} disabled={loading}>
            {t('pages.channelDiscovery.outliersClearAll', 'Limpar tudo')}
          </Button>
          <div className="flex flex-wrap gap-2">
            <Button type="button" variant="secondary" onClick={onSaveSearch} disabled={loading}>
              {t('pages.channelDiscovery.filterSaveSearch', 'Salvar busca')}
            </Button>
            <Button type="button" onClick={onApply} disabled={loading}>
              {loading
                ? t('pages.channelDiscovery.outliersLoading', 'Carregando…')
                : t('pages.channelDiscovery.outliersShowResults', 'Mostrar resultados')}
            </Button>
          </div>
        </DialogFooter>
      </div>
    </Dialog>
  );
}
