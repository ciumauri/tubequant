import { twMerge } from 'tailwind-merge';
import type { ComponentProps } from 'react';

export interface InputProps extends ComponentProps<'input'> {}

export function Input({ className, type, ...props }: InputProps) {
  return (
    <input
      type={type}
      data-slot="input"
      className={twMerge(
        'flex h-10 w-full rounded-lg border border-border bg-surface px-3 py-2 text-base text-foreground ring-offset-surface placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-50 md:text-sm',
        className
      )}
      {...props}
    />
  );
}
