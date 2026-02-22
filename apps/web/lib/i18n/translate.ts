/**
 * Camada de tradução para exibição na língua escolhida no sistema.
 * Dados no banco vêm em inglês; aqui exibimos traduzido quando i18n estiver implementado.
 * Por enquanto retorna o nome em inglês (fallback).
 */

export type Locale = 'en' | 'pt-BR' | 'es'

/** Locale do usuário (futuro: vir de contexto/cookie). Por ora não usado. */
let _locale: Locale = 'pt-BR'

export function setLocale(locale: Locale): void {
  _locale = locale
}

export function getLocale(): Locale {
  return _locale
}

/**
 * Traduz nome de nicho/subnicho para exibição.
 * Banco armazena em inglês; quando i18n existir, retornar tradução por locale.
 */
export function translateNicheName(englishName: string): string {
  if (!englishName?.trim()) return englishName ?? ''
  // TODO: quando i18n estiver implementado, usar chave tipo `niche.${englishName}` e locale
  return englishName.trim()
}

/**
 * Traduz texto genérico por chave (para UI).
 * Por ora retorna o fallback; depois usar dicionário por locale.
 */
export function t(key: string, fallback: string): string {
  // TODO: quando i18n estiver implementado, buscar key no dicionário do locale
  return fallback
}
