'use client';

import { Cpu, Zap, WifiOff } from 'lucide-react';
import { cn } from '@/lib/utils';
import { t } from '@/lib/i18n/translate';
import type { SeoSourceBadgeVariant } from '@/lib/api/seo-extractor';

type Props = {
  variant: SeoSourceBadgeVariant;
  className?: string;
};

export function SeoSourceBadge({ variant, className }: Props) {
  if (variant === 'script_fallback') {
    return (
      <div
        title={t(
          'pages.seoExtractor.seoSourceScriptHint',
          'Modo determinístico: keyword, tags e capítulos vêm do roteiro (fallback quando a IA falha ou devolve dados inválidos).'
        )}
        className={cn(
          'inline-flex max-w-full items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider',
          'border-amber-500/45 bg-amber-500/15 text-amber-900 dark:text-amber-100',
          className
        )}
      >
        <Zap className="size-2.5 shrink-0" aria-hidden />
        <span className="truncate">
          {t('pages.seoExtractor.seoSourceScript', 'SEO rápido')}
        </span>
      </div>
    );
  }

  if (variant === 'error' || variant === 'fallback') {
    return (
      <div
        title={t(
          'pages.seoExtractor.seoSourceClientHint',
          'Resposta local: serviço indisponível ou erro de rede.'
        )}
        className={cn(
          'inline-flex max-w-full items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider',
          'border-orange-500/45 bg-orange-500/12 text-orange-900 dark:text-orange-100',
          className
        )}
      >
        <WifiOff className="size-2.5 shrink-0" aria-hidden />
        <span className="truncate">
          {t('pages.seoExtractor.seoSourceClient', 'Modo offline')}
        </span>
      </div>
    );
  }

  return (
    <div
      title={t(
        'pages.seoExtractor.seoSourceAiHint',
        'Gerado pelo modelo configurado nas suas chaves BYOK.'
      )}
      className={cn(
        'inline-flex max-w-full items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider',
        'border-emerald-500/45 bg-emerald-500/12 text-emerald-900 dark:text-emerald-100',
        className
      )}
    >
      <Cpu className="size-2.5 shrink-0" aria-hidden />
      <span className="truncate">{t('pages.seoExtractor.seoSourceAi', 'IA Expert')}</span>
    </div>
  );
}
