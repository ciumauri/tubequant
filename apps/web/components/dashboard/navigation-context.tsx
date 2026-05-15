'use client';

import { createContext, useContext, useState, useCallback, type ReactNode } from 'react';

/** Page IDs padronizados em inglês (alinhados às rotas). */
export type PageId =
  | 'dashboard'
  | 'videos'
  | 'starter-wizard'
  | 'my-launch'
  | 'my-launches'
  | 'niches'
  | 'content-plans'
  | 'content-generator'
  | 'kit-viral'
  | 'music-studio'
  | 'keyword-analyzer'
  | 'explore-niches'
  | 'channel-tracker'
  | 'title-bank'
  | 'channel-discovery'
  | 'channel-modeling'
  | 'ranking'
  | 'channel-stats'
  | 'insights'
  | 'earnings-estimator'
  | 'admin-scrapers'
  | 'admin-users'
  | 'admin-modules'
  | 'admin-discovery'
  | 'admin-config'
  | 'admin-gateways'
  | 'admin-payments'
  | 'help'
  | 'settings'
  | 'llm-configs'
  | 'billing'
  | 'seo-extractor';

/** pathname → PageId (rotas em inglês). */
export const PATH_TO_PAGE: Record<string, PageId> = {
  '/dashboard': 'dashboard',
  '/dashboard/video-explorer': 'niches',
  '/dashboard/starter-wizard': 'starter-wizard',
  '/dashboard/my-launch': 'my-launch',
  '/dashboard/my-launches': 'my-launches',
  '/dashboard/content-plans': 'content-plans',
  '/dashboard/content-generator': 'content-generator',
  '/dashboard/kit-viral': 'kit-viral',
  '/dashboard/music-studio': 'music-studio',
  '/dashboard/keyword-analyzer': 'keyword-analyzer',
  '/dashboard/explore-niches': 'explore-niches',
  '/dashboard/channel-tracker': 'channel-tracker',
  '/dashboard/title-bank': 'title-bank',
  '/dashboard/channel-discovery': 'channel-discovery',
  '/dashboard/channel-modeling': 'channel-modeling',
  '/dashboard/ranking': 'ranking',
  '/dashboard/channel-stats': 'channel-stats',
  '/dashboard/insights': 'insights',
  '/dashboard/earnings-estimator': 'earnings-estimator',
  '/dashboard/admin-scrapers': 'admin-scrapers',
  '/dashboard/admin-users': 'admin-users',
  '/dashboard/admin-modules': 'admin-modules',
  '/dashboard/admin-discovery': 'admin-discovery',
  '/dashboard/admin-config': 'admin-config',
  '/dashboard/admin-gateways': 'admin-gateways',
  '/dashboard/help': 'help',
  '/dashboard/settings': 'settings',
  '/dashboard/llm-configs': 'llm-configs',
  '/dashboard/billing': 'billing',
  '/dashboard/seo-extractor': 'seo-extractor',
};

export const PAGE_TITLES: Record<PageId, { title: string; subtitle: string }> = {
  dashboard: { title: 'Dashboard', subtitle: 'Monitoramento em tempo real' },
  videos: { title: 'Explorador de Vídeos', subtitle: 'Busca em tempo real no YouTube' },
  'starter-wizard': { title: 'Starter AI', subtitle: 'Encontre o nicho perfeito para você' },
  'my-launch': {
    title: 'Meu Lançamento',
    subtitle: 'Plano de ação de 21 dias: 10 dias com 3 vídeos por dia para lançar seu canal',
  },
  'my-launches': { title: 'Meus Lançamentos', subtitle: 'Gerencie seus lançamentos de canais' },
  niches: { title: 'Explorador de Vídeos', subtitle: 'Busca em tempo real no YouTube' },
  'content-plans': {
    title: 'Planos de Conteúdo',
    subtitle: 'Gerencie seus planos e acompanhe o progresso',
  },
  'content-generator': {
    title: 'Gerador de Conteúdo AI',
    subtitle: 'Scripts, títulos e ideias com IA',
  },
  'kit-viral': {
    title: 'Central do Kit Viral',
    subtitle: 'Roteiro, áudio e estratégia de thumb em um só lugar',
  },
  'music-studio': {
    title: 'Suno Master Studio',
    subtitle: 'Estação de produção de canais de música (Lofi, Synthwave, Meditative)',
  },
  'keyword-analyzer': {
    title: 'Keyword Analyzer',
    subtitle: 'Mede a demanda de busca — o que o público está digitando',
  },
  'explore-niches': {
    title: 'Explorar Nichos',
    subtitle: 'Descubra oportunidades em nichos do YouTube',
  },
  'channel-tracker': {
    title: 'Rastreador de Canais',
    subtitle: 'Acompanhe o desempenho dos seus canais favoritos',
  },
  'title-bank': { title: 'Banco de Títulos', subtitle: 'Inspire-se com títulos que viralizaram' },
  'channel-discovery': {
    title: 'Descoberta de Canais',
    subtitle: 'Encontre canais performáticos globalmente',
  },
  'channel-modeling': {
    title: 'Modelar Canal',
    subtitle: 'Raio-X do canal, pilares e ideias a partir de um link',
  },
  ranking: { title: 'Ranking de Canais', subtitle: 'Explore os melhores canais do YouTube' },
  'channel-stats': { title: 'Estatísticas do Canal', subtitle: 'Análise detalhada de desempenho' },
  insights: {
    title: 'Insights Estratégicos',
    subtitle: 'Métricas avançadas e análise de performance',
  },
  'earnings-estimator': {
    title: 'Estimativa de Ganhos',
    subtitle: 'Estimativa de receitas para canais do YouTube',
  },
  'admin-scrapers': {
    title: 'Scrapers',
    subtitle: 'Status e execução manual dos scrapers',
  },
  'admin-users': { title: 'Usuários', subtitle: 'Controle de usuários do sistema' },
  'admin-modules': {
    title: 'Módulos do menu',
    subtitle: 'Exibir ou ocultar itens do sidebar (modo teste ou ativo)',
  },
  'admin-discovery': {
    title: 'Discovery (monitor)',
    subtitle: 'Volume por país, logs do worker e disparo manual de jobs',
  },
  'admin-config': {
    title: 'Configurações gerais',
    subtitle: 'Render, stock, RunPod e geradores de imagens',
  },
  'admin-gateways': {
    title: 'Gateways de pagamento',
    subtitle: 'Stripe, Mercado Pago e encaminhamento PIX / cartão',
  },
  'admin-payments': {
    title: 'Pagamentos',
    subtitle: 'Todos os pagamentos da plataforma (MP e Stripe) num só lugar',
  },
  help: {
    title: 'Central de Ajuda',
    subtitle: 'Tudo que você precisa saber para usar o TubeQuant',
  },
  settings: { title: 'Configurações', subtitle: 'Personalize sua experiência no TubeQuant' },
  'llm-configs': {
    title: 'Configurações LLM',
    subtitle: 'Gerencie seus provedores de IA e chaves API',
  },
  billing: { title: 'Planos e faturamento', subtitle: 'Escolha seu plano e libere mais slots' },
  'seo-extractor': {
    title: 'SEO Extractor Plus',
    subtitle: 'Extraia elementos SEO virais de roteiros e transcrições',
  },
};

interface NavigationContextValue {
  currentPage: PageId;
  navigateTo: (page: PageId) => void;
}

const NavigationContext = createContext<NavigationContextValue | null>(null);

export function useNavigation() {
  const ctx = useContext(NavigationContext);
  if (!ctx) throw new Error('useNavigation must be used within NavigationProvider');
  return ctx;
}

interface NavigationProviderProps {
  children: ReactNode;
}

export function NavigationProvider({ children }: NavigationProviderProps) {
  const [currentPage, setCurrentPage] = useState<PageId>('dashboard');
  const navigateTo = useCallback((page: PageId) => setCurrentPage(page), []);

  return (
    <NavigationContext.Provider value={{ currentPage, navigateTo }}>
      {children}
    </NavigationContext.Provider>
  );
}
