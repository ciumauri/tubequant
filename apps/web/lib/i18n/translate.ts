/**
 * Camada de tradução para exibição na língua escolhida no sistema.
 * Dados no banco vêm em inglês; aqui exibimos traduzido quando i18n estiver implementado.
 */

import ptBR from '@/locales/pt-BR.json'
import en from '@/locales/en.json'
import es from '@/locales/es.json'

export type Locale = 'en' | 'pt-BR' | 'es'

type Messages = Record<string, unknown>

const messages: Record<Locale, Messages> = {
  'pt-BR': ptBR as Messages,
  en: en as Messages,
  es: es as Messages,
}

/** Locale do usuário (persistido em localStorage no client). */
let _locale: Locale = 'pt-BR'

export function setLocale(locale: Locale): void {
  _locale = locale
  if (typeof window !== 'undefined') {
    try {
      window.localStorage.setItem('tubequant_locale', locale)
    } catch {
      // ignore
    }
  }
}

export function getLocale(): Locale {
  return _locale
}

/** Inicializa locale a partir do localStorage (chamar no client após mount). */
export function initLocaleFromStorage(): void {
  if (typeof window === 'undefined') return
  try {
    const stored = window.localStorage.getItem('tubequant_locale')
    if (stored === 'en' || stored === 'pt-BR' || stored === 'es') _locale = stored
  } catch {
    // ignore
  }
}

function getNested(obj: unknown, path: string): unknown {
  if (obj == null || typeof path !== 'string') return undefined
  const parts = path.split('.')
  let current: unknown = obj
  for (const part of parts) {
    if (current == null || typeof current !== 'object') return undefined
    current = (current as Record<string, unknown>)[part]
  }
  return typeof current === 'string' ? current : undefined
}

/**
 * Traduz texto por chave (ex: "common.expand" → "Expandir").
 * Retorna fallback se a chave não existir no locale atual.
 */
export function t(key: string, fallback: string): string {
  const localeMessages = messages[_locale] ?? messages['pt-BR']
  const value = getNested(localeMessages, key)
  return typeof value === 'string' ? value : fallback
}

/**
 * Traduz nome de nicho/subnicho para exibição.
 * Banco armazena em inglês; usa dicionário do locale quando existir chave niche.<nome>.
 */
export function translateNicheName(englishName: string): string {
  if (!englishName?.trim()) return ''
  const key = `niche.${englishName.trim().toLowerCase().replace(/\s+/g, '_')}`
  const localeMessages = messages[_locale] ?? messages['pt-BR']
  const value = getNested(localeMessages, key)
  return typeof value === 'string' ? value : englishName.trim()
}
