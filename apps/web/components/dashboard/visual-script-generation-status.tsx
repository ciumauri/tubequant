'use client';

import { Loader2 } from 'lucide-react';

import { cn } from '@/lib/utils';

export interface VisualScriptGenerationStatusProps {
  /** Índice da etapa visível (0–3). */
  stepIndex: number;
  /** Quatro mensagens, na ordem do fluxo Motor F. */
  stepLabels: readonly [string, string, string, string];
  /** Texto curto abaixo da barra (ex.: tempo estimado). */
  hint?: string;
  /** Dicas curtas por etapa (tom “premium”), mudam com ``stepIndex``. */
  microTips?: readonly [string, string, string, string];
  className?: string;
}

/**
 * Feedback durante a geração do guia visual (Motor F): sem percentagem real da LLM,
 * usa etapas rotativas + barra indeterminada em quartis para reduzir ansiedade de espera.
 */
export function VisualScriptGenerationStatus({
  stepIndex,
  stepLabels,
  hint,
  microTips,
  className,
}: VisualScriptGenerationStatusProps) {
  const n = stepLabels.length;
  const safeIndex = Math.min(Math.max(stepIndex, 0), n - 1);
  const pct = ((safeIndex + 1) / n) * 100;
  const micro =
    microTips && microTips.length === n ? microTips[safeIndex] : undefined;

  return (
    <div
      role="status"
      aria-live="polite"
      aria-busy="true"
      className={cn(
        'rounded-lg border border-emerald-500/30 bg-emerald-500/[0.07] p-4 shadow-sm dark:border-emerald-400/25 dark:bg-emerald-950/30',
        className
      )}
    >
      <div className="flex items-start gap-3">
        <Loader2
          className="mt-0.5 h-5 w-5 shrink-0 animate-spin text-emerald-500 dark:text-emerald-400"
          aria-hidden
        />
        <div className="min-w-0 flex-1 space-y-2.5">
          <p className="text-base font-medium leading-snug text-foreground sm:text-[17px]">
            {stepLabels[safeIndex]}
          </p>
          <div className="h-2 w-full overflow-hidden rounded-full bg-muted/80 dark:bg-zinc-800/90">
            <div
              className="h-full rounded-full bg-emerald-500/90 transition-[width] duration-700 ease-out dark:bg-emerald-400/85"
              style={{ width: `${pct}%` }}
            />
          </div>
          {hint ? (
            <p className="text-xs leading-relaxed text-muted-foreground sm:text-sm">{hint}</p>
          ) : null}
          {micro ? (
            <p className="border-l-2 border-emerald-500/40 pl-3 text-xs italic leading-relaxed text-emerald-100/85 dark:text-emerald-200/75 sm:text-sm">
              {micro}
            </p>
          ) : null}
        </div>
      </div>
    </div>
  );
}
