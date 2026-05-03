/**
 * Documentos legais por idioma (Termos, Privacidade, LGPD, Cookies).
 */

import type { Locale } from '@/lib/i18n/translate'
import ptBR from '@/content/legal/pt-BR.json'
import en from '@/content/legal/en.json'
import es from '@/content/legal/es.json'

export type LegalPageSlug = 'terms' | 'privacy' | 'lgpd' | 'cookies'

export interface LegalSection {
  heading: string
  paragraphs: string[]
}

export interface LegalDocument {
  metaTitle: string
  metaDescription: string
  title: string
  updated: string
  sections: LegalSection[]
}

export interface LegalBundle {
  common: { backToHome: string }
  terms: LegalDocument
  privacy: LegalDocument
  lgpd: LegalDocument
  cookies: LegalDocument
}

const bundles: Record<Locale, LegalBundle> = {
  'pt-BR': ptBR as LegalBundle,
  en: en as LegalBundle,
  es: es as LegalBundle,
}

export function getLegalBundle(locale: Locale): LegalBundle {
  return bundles[locale] ?? bundles['pt-BR']
}

export function getLegalDocument(locale: Locale, slug: LegalPageSlug): LegalDocument {
  const bundle = getLegalBundle(locale)
  return bundle[slug]
}

export function getLegalCommon(locale: Locale): { backToHome: string } {
  return getLegalBundle(locale).common
}
