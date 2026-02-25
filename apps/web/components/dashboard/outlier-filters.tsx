'use client';

import { useState, useCallback } from 'react';
import { tv } from 'tailwind-variants';
import { twMerge } from 'tailwind-merge';
import { Download } from 'lucide-react';
import type { OutlierFilters } from '@/lib/api/dashboard';
import { useLocale } from '@/lib/contexts/locale-context';
import { t } from '@/lib/i18n/translate';

const filterStyles = tv({
  base: 'space-y-4',
});

const filterGroupStyles = tv({
  base: 'grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4',
});

const labelStyles = tv({
  base: 'block text-sm font-medium text-foreground mb-1',
});

const inputStyles = tv({
  base: 'w-full px-3 py-2.5 bg-surface border border-border rounded-lg text-foreground text-sm placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-ring',
});

const selectStyles = tv({
  base: 'w-full px-3 py-2.5 bg-surface border border-border rounded-lg text-foreground text-sm focus:outline-none focus:ring-2 focus:ring-ring',
});

const buttonStyles = tv({
  base: 'inline-flex items-center justify-center px-4 py-2 rounded-md font-medium transition-colors',
  variants: {
    variant: {
      primary: 'bg-primary text-primary-foreground hover:bg-primary/90',
      secondary: 'bg-secondary text-secondary-foreground hover:bg-secondary/90',
      ghost: 'hover:bg-muted',
    },
  },
  defaultVariants: {
    variant: 'primary',
  },
});

interface OutlierFiltersProps {
  channels: Array<{ id: string; title: string }>;
  filters: OutlierFilters;
  onFiltersChange: (filters: OutlierFilters) => void;
  onApplyFilters: () => void;
  onResetFilters: () => void;
  onExportCSV?: () => void;
  isLoading?: boolean;
  isExporting?: boolean;
}

export function OutlierFiltersPanel({
  channels,
  filters,
  onFiltersChange,
  onApplyFilters,
  onResetFilters,
  onExportCSV,
  isLoading = false,
  isExporting = false,
}: OutlierFiltersProps) {
  useLocale();
  const [isExpanded, setIsExpanded] = useState(false);

  const handleChange = useCallback(
    (key: keyof OutlierFilters, value: string | number | boolean | undefined) => {
      onFiltersChange({
        ...filters,
        [key]: value === '' ? undefined : value,
      });
    },
    [filters, onFiltersChange]
  );

  const hasActiveFilters = Object.values(filters).some(
    (v) => v !== undefined && v !== ''
  );

  return (
    <div data-slot="outlier-filters" className={filterStyles()}>
      <div className="flex items-center justify-between">
        <button
          type="button"
          onClick={() => setIsExpanded(!isExpanded)}
          className={twMerge(
            buttonStyles({ variant: 'ghost' }),
            'text-sm font-medium'
          )}
        >
          <span className="mr-2">{isExpanded ? '▼' : '▶'}</span>
          {t('dashboard.outlierFilters.advancedFilters', 'Filtros Avançados')}
          {hasActiveFilters && (
            <span className="ml-2 px-2 py-0.5 bg-primary text-primary-foreground text-xs rounded-full">
              {t('dashboard.outlierFilters.active', 'Ativos')}
            </span>
          )}
        </button>

        {hasActiveFilters && (
          <button
            type="button"
            onClick={onResetFilters}
            className={buttonStyles({ variant: 'ghost' })}
            disabled={isLoading}
          >
            {t('dashboard.outlierFilters.clearFilters', 'Limpar filtros')}
          </button>
        )}
        
        {onExportCSV && (
          <button
            type="button"
            onClick={onExportCSV}
            className={twMerge(
              buttonStyles({ variant: 'secondary' }),
              'flex items-center gap-2'
            )}
            disabled={isLoading || isExporting}
          >
            <Download className="w-4 h-4" />
            {isExporting ? t('dashboard.outlierFilters.exporting', 'Exportando...') : t('pages.bancoTitulos.exportCsv', 'Exportar CSV')}
          </button>
        )}
      </div>

      {isExpanded && (
        <div className="p-4 bg-surface border border-border rounded-lg space-y-4">
          <div className={filterGroupStyles()}>
            {/* Canal */}
            <div>
              <label className={labelStyles()} htmlFor="channel-filter">
                {t('dashboard.outlierFilters.channel', 'Canal')}
              </label>
              <select
                id="channel-filter"
                value={filters.channel_id || ''}
                onChange={(e) => handleChange('channel_id', e.target.value || undefined)}
                className={selectStyles()}
              >
                <option value="">{t('dashboard.outlierFilters.allChannels', 'Todos os canais')}</option>
                {channels.map((channel) => (
                  <option key={channel.id} value={channel.id}>
                    {channel.title}
                  </option>
                ))}
              </select>
            </div>

            {/* Tipo de vídeo */}
            <div>
              <label className={labelStyles()} htmlFor="type-filter">
                {t('dashboard.outlierFilters.videoType', 'Tipo de Vídeo')}
              </label>
              <select
                id="type-filter"
                value={
                  filters.is_short === undefined
                    ? ''
                    : filters.is_short
                    ? 'short'
                    : 'long'
                }
                onChange={(e) => {
                  const value = e.target.value;
                  handleChange(
                    'is_short',
                    value === '' ? undefined : value === 'short'
                  );
                }}
                className={selectStyles()}
              >
                <option value="">{t('dashboard.outlierFilters.all', 'Todos')}</option>
                <option value="short">{t('dashboard.outlierFilters.shorts', 'Shorts')}</option>
                <option value="long">{t('dashboard.outlierFilters.longVideos', 'Vídeos Longos')}</option>
              </select>
            </div>

            {/* Ordenação */}
            <div>
              <label className={labelStyles()} htmlFor="sort-by">
                {t('dashboard.outlierFilters.sortBy', 'Ordenar por')}
              </label>
              <div className="flex gap-2">
                <select
                  id="sort-by"
                  value={filters.sort_by || 'last_vph'}
                  onChange={(e) =>
                    handleChange('sort_by', e.target.value as OutlierFilters['sort_by'])
                  }
                  className={twMerge(selectStyles(), 'flex-1')}
                >
                  <option value="last_vph">{t('dashboard.outlierFilters.vph', 'VPH')}</option>
                  <option value="total_views">{t('dashboard.outlierFilters.totalViews', 'Views Total')}</option>
                  <option value="published_at">{t('dashboard.outlierFilters.publishDate', 'Data Publicação')}</option>
                  <option value="title">{t('dashboard.outlierFilters.title', 'Título')}</option>
                </select>
                <select
                  value={filters.sort_order || 'desc'}
                  onChange={(e) =>
                    handleChange('sort_order', e.target.value as 'asc' | 'desc')
                  }
                  className={twMerge(selectStyles(), 'w-24')}
                >
                  <option value="desc">↓</option>
                  <option value="asc">↑</option>
                </select>
              </div>
            </div>

            {/* VPH Mínimo */}
            <div>
              <label className={labelStyles()} htmlFor="min-vph">
                {t('dashboard.outlierFilters.minVph', 'VPH Mínimo')}
              </label>
              <input
                id="min-vph"
                type="number"
                placeholder={t('outlierFiltersExt.minVphPlaceholder', 'Ex: 1000')}
                value={filters.min_vph || ''}
                onChange={(e) =>
                  handleChange(
                    'min_vph',
                    e.target.value ? parseFloat(e.target.value) : undefined
                  )
                }
                className={inputStyles()}
              />
            </div>

            {/* VPH Máximo */}
            <div>
              <label className={labelStyles()} htmlFor="max-vph">
                {t('dashboard.outlierFilters.maxVph', 'VPH Máximo')}
              </label>
              <input
                id="max-vph"
                type="number"
                placeholder={t('outlierFiltersExt.maxVphPlaceholder', 'Ex: 50000')}
                value={filters.max_vph || ''}
                onChange={(e) =>
                  handleChange(
                    'max_vph',
                    e.target.value ? parseFloat(e.target.value) : undefined
                  )
                }
                className={inputStyles()}
              />
            </div>

            {/* Limite de resultados */}
            <div>
              <label className={labelStyles()} htmlFor="limit">
                {t('dashboard.outlierFilters.resultLimit', 'Limite de Resultados')}
              </label>
              <select
                id="limit"
                value={filters.limit || 100}
                onChange={(e) =>
                  handleChange('limit', parseInt(e.target.value, 10))
                }
                className={selectStyles()}
              >
                <option value={50}>50</option>
                <option value={100}>100</option>
                <option value={200}>200</option>
                <option value={500}>500</option>
              </select>
            </div>

            {/* Data Inicial */}
            <div>
              <label className={labelStyles()} htmlFor="date-from">
                {t('dashboard.outlierFilters.startDate', 'Data Inicial')}
              </label>
              <input
                id="date-from"
                type="date"
                value={filters.date_from || ''}
                onChange={(e) => handleChange('date_from', e.target.value || undefined)}
                className={inputStyles()}
              />
            </div>

            {/* Data Final */}
            <div>
              <label className={labelStyles()} htmlFor="date-to">
                {t('dashboard.outlierFilters.endDate', 'Data Final')}
              </label>
              <input
                id="date-to"
                type="date"
                value={filters.date_to || ''}
                onChange={(e) => handleChange('date_to', e.target.value || undefined)}
                className={inputStyles()}
              />
            </div>

            {/* Busca por título */}
            <div className="sm:col-span-2 lg:col-span-1">
              <label className={labelStyles()} htmlFor="search">
                {t('dashboard.outlierFilters.searchInTitle', 'Buscar no Título')}
              </label>
              <input
                id="search"
                type="text"
                placeholder={t('outlierFiltersExt.searchPlaceholder', 'Ex: tutorial, review...')}
                value={filters.search || ''}
                onChange={(e) => handleChange('search', e.target.value || undefined)}
                className={inputStyles()}
              />
            </div>
          </div>

          <div className="flex justify-end gap-2 pt-2 border-t border-border">
            <button
              type="button"
              onClick={onResetFilters}
              className={buttonStyles({ variant: 'secondary' })}
              disabled={isLoading}
            >
              {t('dashboard.outlierFilters.clear', 'Limpar')}
            </button>
            <button
              type="button"
              onClick={onApplyFilters}
              className={buttonStyles({ variant: 'primary' })}
              disabled={isLoading}
            >
              {isLoading ? t('dashboard.summaryLoading', 'Carregando...') : t('dashboard.outlierFilters.applyFilters', 'Aplicar Filtros')}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
