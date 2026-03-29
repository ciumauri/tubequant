'use client'

import { useState, useRef, useEffect } from 'react'
import Image from 'next/image'
import { ChevronDown } from 'lucide-react'
import { setLocale, getLocale, type Locale } from '@/lib/i18n/translate'
import { t } from '@/lib/i18n/translate'
import { cn } from '@/lib/utils'

const LOCALE_OPTIONS: { value: Locale; flag: string; labelKey: string }[] = [
  { value: 'en', flag: '/images/EN.svg', labelKey: 'common.language.english' },
  { value: 'es', flag: '/images/ES.svg', labelKey: 'common.language.spanish' },
  { value: 'pt-BR', flag: '/images/PT.svg', labelKey: 'common.language.portuguese' },
]

export function LocaleSwitcherLanding() {
  const [locale, setLocaleState] = useState<Locale>('pt-BR')
  const [open, setOpen] = useState(false)
  const ref = useRef<HTMLDivElement>(null)

  // Initialize locale from localStorage on mount
  useEffect(() => {
    if (typeof window !== 'undefined') {
      const stored = window.localStorage.getItem('tubequant_locale')
      if (stored === 'en' || stored === 'pt-BR' || stored === 'es') {
        setLocaleState(stored)
      }
    }
  }, [])

  const current = LOCALE_OPTIONS.find((o) => o.value === locale) ?? LOCALE_OPTIONS[0]

  const handleLocaleChange = (newLocale: Locale) => {
    setLocale(newLocale)
    setLocaleState(newLocale)
    setOpen(false)
  }

  useEffect(() => {
    function handleClickOutside(e: MouseEvent) {
      if (ref.current && !ref.current.contains(e.target as Node)) {
        setOpen(false)
      }
    }
    if (open) document.addEventListener('click', handleClickOutside)
    return () => document.removeEventListener('click', handleClickOutside)
  }, [open])

  return (
    <div ref={ref} className="relative" role="group" aria-label={t('common.languageLabel', 'Idioma')}>
      <button
        type="button"
        onClick={() => setOpen(!open)}
        aria-expanded={open}
        aria-haspopup="listbox"
        className="flex h-9 items-center gap-2 rounded-lg border border-border bg-surface-overlay px-2.5 py-1.5 text-sm text-foreground transition-colors hover:bg-accent hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      >
        <Image
          src={current.flag}
          alt=""
          width={20}
          height={14}
          unoptimized
          className="h-[14px] w-5 shrink-0 rounded-sm object-cover"
        />
        <ChevronDown className={cn('size-4 shrink-0 text-foreground-subtle transition-transform', open && 'rotate-180')} />
      </button>

      {open && (
        <div
          role="listbox"
          className="absolute right-0 top-full z-50 mt-2 min-w-[160px] rounded-xl border border-border bg-surface-raised py-1.5 shadow-2xl"
        >
          {LOCALE_OPTIONS.map((opt) => (
            <button
              key={opt.value}
              type="button"
              role="option"
              aria-selected={locale === opt.value}
              onClick={() => handleLocaleChange(opt.value)}
              className={cn(
                'flex w-full items-center gap-3 px-4 py-2.5 text-sm text-foreground transition-colors hover:bg-accent',
                locale === opt.value && 'bg-accent/50'
              )}
            >
              <Image
                src={opt.flag}
                alt=""
                width={24}
                height={16}
                unoptimized
                className="h-4 w-6 shrink-0 rounded-sm object-cover"
              />
              {t(opt.labelKey, opt.value === 'en' ? 'English' : opt.value === 'es' ? 'Español' : 'Português')}
            </button>
          ))}
        </div>
      )}
    </div>
  )
}
