export interface FAQItem {
  question: string
  answer: string
  category: string
}

export const faqData: FAQItem[] = [
  {
    question: 'O que é o TubeQuant?',
    answer:
      'O TubeQuant é uma ferramenta profissional para monitorar canais do YouTube e descobrir vídeos que estão "bombando" (recebendo muitas visualizações rapidamente). Ele ajuda você a identificar tendências, calcular ganhos e analisar a concorrência.',
    category: 'básico',
  },
  {
    question: 'Como encontro o ID de um canal do YouTube?',
    answer:
      "Vá ao canal do YouTube → URL terá o ID depois de '/channel/'. Ex: https://www.youtube.com/channel/UCuAXFkgsw1L7xaCfnd5JJOw. O ID é a parte após 'channel/'.",
    category: 'básico',
  },
  {
    question: 'O que significa VPH (Views Per Hour)?',
    answer:
      "VPH é 'Visualizações Por Hora' - a métrica principal do sistema. Mostra se um vídeo está 'bombando' ou não. Um vídeo com VPH alto está recebendo muitas visualizações em pouco tempo.",
    category: 'conceitos',
  },
  {
    question: 'O que é um vídeo outlier?',
    answer:
      'Um vídeo outlier está performando muito acima da média do canal (geralmente 3x mais visualizações por hora). Isso geralmente indica um vídeo viral que merece atenção especial.',
    category: 'conceitos',
  },
  {
    question: 'Como adiciono canais para monitorar?',
    answer:
      "No menu lateral, clique em 'Rastreador de Canais' → Adicione os IDs dos canais que quer acompanhar → O sistema começará a coletar dados automaticamente.",
    category: 'uso',
  },
  {
    question: 'Com que frequência os dados são atualizados?',
    answer:
      'O sistema coleta dados automaticamente a cada 2 horas para respeitar os limites da API do YouTube e garantir dados consistentes.',
    category: 'uso',
  },
  {
    question: 'Como funciona o Earnings Estimator?',
    answer:
      'O Earnings Estimator calcula quanto um canal fatura considerando o nicho (finanças, jogos, etc.), país (US, BR, etc.) e volume de views. Mostra valores mínimos, médios e máximos com nível de confiança.',
    category: 'features',
  },
  {
    question: 'O que é o Hybrid Data Config?',
    answer:
      'É uma configuração avançada que permite usar múltiplas fontes de dados (API oficial + scraping) para obter informações mais completas e detalhadas dos canais.',
    category: 'features',
  },
  {
    question: 'Como uso os outliers a meu favor?',
    answer:
      'Analise o título, thumbnail e comentários dos vídeos outliers. Identifique padrões e use esses aprendizados em seus próprios vídeos para replicar o sucesso.',
    category: 'estratégias',
  },
  {
    question: 'Para que serve o ranking de canais?',
    answer:
      'O ranking mostra os melhores canais por categoria, ajudando você a descobrir quem está se destacando no seu nicho e aprender com os melhores.',
    category: 'features',
  },
]

export const categories = [
  { id: 'todos', label: 'Todos', color: 'bg-gray-100 text-gray-800' },
  { id: 'básico', label: 'Básico', color: 'bg-blue-100 text-blue-800' },
  { id: 'conceitos', label: 'Conceitos', color: 'bg-green-100 text-green-800' },
  { id: 'uso', label: 'Como Usar', color: 'bg-yellow-100 text-yellow-800' },
  { id: 'features', label: 'Funcionalidades', color: 'bg-purple-100 text-purple-800' },
  { id: 'estratégias', label: 'Estratégias', color: 'bg-red-100 text-red-800' },
] as const