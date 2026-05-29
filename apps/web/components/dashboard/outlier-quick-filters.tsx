'use client';

import { Film, LayoutGrid, Smartphone } from 'lucide-react';

import { cn } from '@/lib/utils';
import { t } from '@/lib/i18n/translate';
import type { OutlierContentType } from '@/components/dashboard/outlier-discovery-filters-modal';

type OutlierQuickFiltersProps = {
  contentType: OutlierContentType;
  onChange: (contentType: OutlierContentType) => void;
  disabled?: boolean;
};

function QuickChip({
  active,
  onClick,
  title,
  disabled,
  children,
}: {
  active: boolean;
  onClick: () => void;
  title: string;
  disabled?: boolean;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      title={title}
      aria-pressed={active}
      disabled={disabled}
      onClick={onClick}
      className={cn(
        'inline-flex h-9 shrink-0 items-center gap-1.5 rounded-lg border px-2.5 text-xs font-medium transition-colors',
        'disabled:pointer-events-none disabled:opacity-50',
        active
          ? 'border-brand bg-brand/15 text-foreground'
          : 'border-border bg-zinc-900/60 text-muted-foreground hover:border-muted-foreground/40 hover:text-foreground',
      )}
    >
      {children}
    </button>
  );
}

const CONTENT_TYPES: {
  value: OutlierContentType;
  icon: React.ReactNode;
  labelKey: string;
  fallback: string;
}[] = [
  {
    value: 'all',
    icon: <LayoutGrid className="size-3.5 shrink-0" aria-hidden />,
    labelKey: 'pages.channelDiscovery.outliersContentAll',
    fallback: 'Todos',
  },
  {
    value: 'video',
    icon: <Film className="size-3.5 shrink-0" aria-hidden />,
    labelKey: 'pages.channelDiscovery.quickFilterLong',
    fallback: 'Vídeo',
  },
  {
    value: 'short',
    icon: <Smartphone className="size-3.5 shrink-0" aria-hidden />,
    labelKey: 'pages.channelDiscovery.quickFilterShort',
    fallback: 'Short',
  },
];

export function OutlierQuickFilters({
  contentType,
  onChange,
  disabled = false,
}: OutlierQuickFiltersProps) {
  return (
    <div
      className="flex shrink-0 items-center gap-1"
      role="toolbar"
      aria-label={t('pages.channelDiscovery.quickFiltersAria', 'Tipo de vídeo')}
    >
      {CONTENT_TYPES.map((opt) => (
        <QuickChip
          key={opt.value}
          active={contentType === opt.value}
          disabled={disabled}
          title={t(opt.labelKey, opt.fallback)}
          onClick={() => onChange(opt.value)}
        >
          {opt.icon}
          <span>{t(opt.labelKey, opt.fallback)}</span>
        </QuickChip>
      ))}
    </div>
  );
}
