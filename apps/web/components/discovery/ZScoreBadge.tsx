'use client';

import { cn } from '@/lib/utils';

export type ZScoreBadgeProps = {
  zScore: number;
  className?: string;
  /** Texto nativo de ajuda (acessibilidade). */
  tooltip?: string;
};

/**
 * Badge de confiança estatística (Z-score vs. baseline do canal no índice discovery).
 */
export function ZScoreBadge({ zScore, className, tooltip }: ZScoreBadgeProps) {
  if (!Number.isFinite(zScore) || zScore < 1.5) return null;

  const style =
    zScore >= 3.5
      ? 'bg-purple-600 text-white shadow-lg shadow-purple-500/50 animate-pulse'
      : zScore >= 2
        ? 'bg-orange-500 text-white'
        : 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-100';

  const defaultTip = `Z = ${zScore.toFixed(2)}: desvios padrão acima da média de views do canal (amostra no índice).`;

  return (
    <span
      title={tooltip ?? defaultTip}
      className={cn(
        'inline-flex shrink-0 items-center rounded px-2 py-0.5 text-[10px] font-black uppercase tracking-wide',
        style,
        className,
      )}
    >
      Z {zScore.toFixed(2)}
    </span>
  );
}
