'use client'

import { createContext, useContext, useState, useEffect, useCallback, type ReactNode } from 'react'
import { getLocale, setLocale as setLocaleModule, initLocaleFromStorage, type Locale } from '@/lib/i18n/translate'

interface LocaleContextType {
  locale: Locale
  setLocale: (locale: Locale) => void
}

const LocaleContext = createContext<LocaleContextType | undefined>(undefined)

export function LocaleProvider({ children }: { children: ReactNode }) {
  const [locale, setLocaleState] = useState<Locale>(() => getLocale())

  useEffect(() => {
    initLocaleFromStorage()
    setLocaleState(getLocale())
  }, [])

  useEffect(() => {
    const lang = locale === 'pt-BR' ? 'pt-BR' : locale === 'es' ? 'es' : 'en'
    if (typeof document !== 'undefined') document.documentElement.lang = lang
  }, [locale])

  const setLocale = useCallback((newLocale: Locale) => {
    setLocaleModule(newLocale)
    setLocaleState(newLocale)
  }, [])

  return (
    <LocaleContext.Provider value={{ locale, setLocale }}>
      {children}
    </LocaleContext.Provider>
  )
}

export function useLocale(): LocaleContextType {
  const ctx = useContext(LocaleContext)
  if (ctx === undefined) {
    return {
      locale: getLocale(),
      setLocale: (l: Locale) => {
        setLocaleModule(l)
      },
    }
  }
  return ctx
}
