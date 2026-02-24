'use client'

import { useLocale } from '@/lib/contexts/locale-context'
import type { Locale } from '@/lib/i18n/translate'
import { cn } from '@/lib/utils'

const LOCALE_OPTIONS: { value: Locale; label: string }[] = [
  { value: 'pt-BR', label: 'PT' },
  { value: 'es', label: 'ES' },
  { value: 'en', label: 'EN' },
]

export function LocaleSwitcher() {
  const { locale, setLocale } = useLocale()

  return (
    <div className="flex rounded-lg border border-border bg-surface-overlay p-0.5" role="group" aria-label="Idioma">
      {LOCALE_OPTIONS.map((opt) => (
        <button
          key={opt.value}
          type="button"
          onClick={() => setLocale(opt.value)}
          className={cn(
            'rounded-md px-2 py-1 text-xs font-medium transition-colors',
            locale === opt.value
              ? 'bg-primary text-primary-foreground'
              : 'text-foreground-subtle hover:text-foreground hover:bg-accent'
          )}
        >
          {opt.label}
        </button>
      ))}
    </div>
  )
}
