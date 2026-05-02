import type { ReactNode } from 'react';
import { cn } from '@/lib/utils';

export function Hint({
  children,
  text,
  side = 'top',
  align = 'center',
  className,
}: {
  children: ReactNode;
  text: string;
  side?: 'top' | 'bottom' | 'left' | 'right';
  align?: 'start' | 'center' | 'end';
  className?: string;
}) {
  if (!text?.trim()) return <>{children}</>;

  const sidePos =
    side === 'top'
      ? 'bottom-full mb-2'
      : side === 'bottom'
        ? 'top-full mt-2'
        : side === 'left'
          ? 'right-full mr-2'
          : 'left-full ml-2';

  const alignPos =
    side === 'top' || side === 'bottom'
      ? align === 'start'
        ? 'left-0'
        : align === 'end'
          ? 'right-0'
          : 'left-1/2 -translate-x-1/2'
      : align === 'start'
        ? 'top-0'
        : align === 'end'
          ? 'bottom-0'
          : 'top-1/2 -translate-y-1/2';

  return (
    <span data-slot="hint" className={cn('relative inline-flex group/hint', className)}>
      {children}
      <span
        role="tooltip"
        className={cn(
          'pointer-events-none absolute z-50 whitespace-nowrap rounded-md border border-border bg-surface-raised px-2 py-1 text-xs text-foreground-subtle shadow-sm',
          'opacity-0 translate-y-0.5 transition duration-150',
          'group-hover/hint:opacity-100 group-hover/hint:-translate-y-0.5',
          sidePos,
          alignPos
        )}
      >
        {text}
      </span>
    </span>
  );
}

