/**
 * Páginas institucionais do footer (sobre, blog, contato, etc.) — conteúdo por idioma.
 */

import type { Locale } from '@/lib/i18n/translate'
import ptBR from '@/content/stubs/pt-BR.json'
import en from '@/content/stubs/en.json'
import es from '@/content/stubs/es.json'

export type StubSlug =
  | 'about'
  | 'blog'
  | 'careers'
  | 'contact'
  | 'docs'
  | 'tutorials'
  | 'webinars'
  | 'community'

export interface StubPage {
  metaTitle: string
  metaDescription: string
  title: string
  paragraphs: string[]
}

interface StubBundle {
  common: { backToHome: string }
  pages: Record<StubSlug, StubPage>
}

const bundles: Record<Locale, StubBundle> = {
  'pt-BR': ptBR as StubBundle,
  en: en as StubBundle,
  es: es as StubBundle,
}

export function getStubBundle(locale: Locale): StubBundle {
  return bundles[locale] ?? bundles['pt-BR']
}

export function getStubPage(locale: Locale, slug: StubSlug): StubPage {
  return getStubBundle(locale).pages[slug]
}

export function getStubCommon(locale: Locale): { backToHome: string } {
  return getStubBundle(locale).common
}
