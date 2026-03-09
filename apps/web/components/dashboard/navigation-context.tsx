'use client'

import { createContext, useContext, useState, useCallback, type ReactNode } from 'react'

export type PageId = 'dashboard' | 'videos' | 'starter-wizard' | 'my-launch' | 'my-launches' | 'niches' | 'content-plans' | 'gerador-conteudo' | 'kit-viral' | 'music-studio' | 'keyword-analyzer' | 'explorar-nichos' | 'rastreador-canais' | 'banco-titulos' | 'channel-discovery' | 'ranking' | 'channel-stats' | 'insights' | 'earnings-estimator' | 'admin-scrapers' | 'admin-users' | 'admin-modules' | 'ajuda' | 'configuracoes' | 'llm-configs' | 'billing'

/** pathname → PageId para título no header (todas as sub-rotas) */
export const PATH_TO_PAGE: Record<string, PageId> = {
  '/dashboard': 'dashboard',
  '/dashboard/videos': 'niches',
  '/dashboard/starter-wizard': 'starter-wizard',
  '/dashboard/my-launch': 'my-launch',
  '/dashboard/my-launches': 'my-launches',
  '/dashboard/niches': 'niches', // redireciona para /dashboard/videos
  '/dashboard/content-plans': 'content-plans',
  '/dashboard/gerador-conteudo': 'gerador-conteudo',
  '/dashboard/kit-viral': 'kit-viral',
  '/dashboard/music-studio': 'music-studio',
  '/dashboard/keyword-analyzer': 'keyword-analyzer',
  '/dashboard/explorar-nichos': 'explorar-nichos',
  '/dashboard/rastreador-canais': 'rastreador-canais',
  '/dashboard/banco-titulos': 'banco-titulos',
  '/dashboard/channel-discovery': 'channel-discovery',
  '/dashboard/ranking': 'ranking',
  '/dashboard/estatisticas': 'channel-stats',
  '/dashboard/insights': 'insights',
  '/dashboard/earnings-estimator': 'earnings-estimator',
  '/dashboard/admin-scrapers': 'admin-scrapers',
  '/dashboard/admin-users': 'admin-users',
  '/dashboard/admin-modules': 'admin-modules',
  '/dashboard/ajuda': 'ajuda',
  '/dashboard/configuracoes': 'configuracoes',
  '/dashboard/llm-configs': 'llm-configs',
  '/dashboard/billing': 'billing',
}

export const PAGE_TITLES: Record<PageId, { title: string; subtitle: string }> = {
  dashboard: { title: 'Dashboard', subtitle: 'Monitoramento em tempo real' },
  videos: { title: 'Explorador de Vídeos', subtitle: 'Busca em tempo real no YouTube' },
  'starter-wizard': { title: 'Starter AI', subtitle: 'Encontre o nicho perfeito para você' },
  'my-launch': { title: 'Meu Lançamento', subtitle: 'Plano de ação de 21 dias: 10 dias com 3 vídeos por dia para lançar seu canal' },
  'my-launches': { title: 'Meus Lançamentos', subtitle: 'Gerencie seus lançamentos de canais' },
  niches: { title: 'Explorador de Vídeos', subtitle: 'Busca em tempo real no YouTube' },
  'content-plans': { title: 'Planos de Conteúdo', subtitle: 'Gerencie seus planos e acompanhe o progresso' },
  'gerador-conteudo': { title: 'Gerador de Conteúdo AI', subtitle: 'Scripts, títulos e ideias com IA' },
  'kit-viral': { title: 'Central do Kit Viral', subtitle: 'Roteiro, áudio e estratégia de thumb em um só lugar' },
  'music-studio': { title: 'Suno Master Studio', subtitle: 'Estação de produção de canais de música (Lofi, Synthwave, Meditative)' },
  'keyword-analyzer': { title: 'Keyword Analyzer', subtitle: 'Mede a demanda de busca — o que o público está digitando' },
  'explorar-nichos': { title: 'Explorar Nichos', subtitle: 'Descubra oportunidades em nichos do YouTube' },
  'rastreador-canais': { title: 'Rastreador de Canais', subtitle: 'Acompanhe o desempenho dos seus canais favoritos' },
  'banco-titulos': { title: 'Banco de Títulos', subtitle: 'Inspire-se com títulos que viralizaram' },
  'channel-discovery': { title: 'Descoberta de Canais', subtitle: 'Encontre canais performáticos globalmente' },
  ranking: { title: 'Ranking de Canais', subtitle: 'Explore os melhores canais do YouTube' },
  'channel-stats': { title: 'Estatísticas do Canal', subtitle: 'Análise detalhada de desempenho' },
  insights: { title: 'Insights Estratégicos', subtitle: 'Métricas avançadas e análise de performance' },
  'earnings-estimator': { title: 'Earnings Estimator', subtitle: 'Estimativa de receitas para canais do YouTube' },
  'admin-scrapers': { title: 'Admin – Scrapers', subtitle: 'Status e execução manual dos scrapers' },
  'admin-users': { title: 'Admin – Usuários', subtitle: 'Controle de usuários do sistema' },
  'admin-modules': { title: 'Admin – Módulos do menu', subtitle: 'Exibir ou ocultar itens do sidebar (modo teste ou ativo)' },
  ajuda: { title: 'Central de Ajuda', subtitle: 'Tudo que você precisa saber para usar o TubeQuant' },
  configuracoes: { title: 'Configurações', subtitle: 'Personalize sua experiência no TubeQuant' },
  'llm-configs': { title: 'Configurações LLM', subtitle: 'Gerencie seus provedores de IA e chaves API' },
  billing: { title: 'Planos e faturamento', subtitle: 'Escolha seu plano e libere mais slots' },
}

interface NavigationContextValue {
  currentPage: PageId
  navigateTo: (page: PageId) => void
}

const NavigationContext = createContext<NavigationContextValue | null>(null)

export function useNavigation() {
  const ctx = useContext(NavigationContext)
  if (!ctx) throw new Error('useNavigation must be used within NavigationProvider')
  return ctx
}

interface NavigationProviderProps {
  children: ReactNode
}

export function NavigationProvider({ children }: NavigationProviderProps) {
  const [currentPage, setCurrentPage] = useState<PageId>('dashboard')
  const navigateTo = useCallback((page: PageId) => setCurrentPage(page), [])

  return (
    <NavigationContext.Provider value={{ currentPage, navigateTo }}>
      {children}
    </NavigationContext.Provider>
  )
}
