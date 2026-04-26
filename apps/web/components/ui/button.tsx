import { Slot } from '@radix-ui/react-slot';
import { tv, type VariantProps } from 'tailwind-variants';
import { twMerge } from 'tailwind-merge';
import type { ComponentProps } from 'react';

export const buttonVariants = tv({
  base: [
    'inline-flex cursor-pointer items-center justify-center font-medium rounded-lg border transition-colors',
    'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
    'data-[disabled]:pointer-events-none data-[disabled]:opacity-50',
  ],
  variants: {
    variant: {
      default: 'border-primary bg-primary text-primary-foreground hover:bg-primary/90',
      primary: 'border-primary bg-primary text-primary-foreground hover:bg-primary/90',
      secondary: 'border-border bg-secondary text-secondary-foreground hover:bg-secondary/80',
      destructive:
        'border-destructive bg-destructive text-destructive-foreground hover:bg-destructive/90',
      ghost: 'border-transparent bg-transparent text-muted-foreground hover:bg-muted',
      outline: 'border-input bg-background hover:bg-brand/15 hover:text-brand',
      link: 'border-transparent bg-transparent text-primary underline-offset-4 hover:underline',
    },
    size: {
      sm: 'h-9 px-3 gap-1.5 text-sm rounded-md',
      md: 'h-10 px-4 py-2 gap-2 text-sm',
      lg: 'h-11 px-8 gap-2.5 text-base rounded-md',
      icon: 'h-10 w-10',
    },
  },
  defaultVariants: { variant: 'default', size: 'md' },
});

export interface ButtonProps
  extends ComponentProps<'button'>,
    VariantProps<typeof buttonVariants> {
  asChild?: boolean;
}

export function Button({ className, variant, size, asChild = false, type, ...props }: ButtonProps) {
  const Comp = asChild ? Slot : 'button';
  return (
    <Comp
      type={asChild ? undefined : (type ?? 'button')}
      data-slot="button"
      className={twMerge(buttonVariants({ variant, size }), className)}
      {...props}
    />
  );
}
