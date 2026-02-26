export interface FAQItem {
  questionKey: string
  answerKey: string
  category: string
}

export const faqData: FAQItem[] = [
  { questionKey: 'ajuda.faq1Q', answerKey: 'ajuda.faq1A', category: 'básico' },
  { questionKey: 'ajuda.faq2Q', answerKey: 'ajuda.faq2A', category: 'básico' },
  { questionKey: 'ajuda.faq3Q', answerKey: 'ajuda.faq3A', category: 'conceitos' },
  { questionKey: 'ajuda.faq4Q', answerKey: 'ajuda.faq4A', category: 'conceitos' },
  { questionKey: 'ajuda.faq5Q', answerKey: 'ajuda.faq5A', category: 'uso' },
  { questionKey: 'ajuda.faq6Q', answerKey: 'ajuda.faq6A', category: 'uso' },
  { questionKey: 'ajuda.faq7Q', answerKey: 'ajuda.faq7A', category: 'features' },
  { questionKey: 'ajuda.faq8Q', answerKey: 'ajuda.faq8A', category: 'features' },
  { questionKey: 'ajuda.faq9Q', answerKey: 'ajuda.faq9A', category: 'estratégias' },
  { questionKey: 'ajuda.faq10Q', answerKey: 'ajuda.faq10A', category: 'features' },
]

export const categories = [
  { id: 'todos', label: 'Todos', color: 'bg-gray-100 text-gray-800' },
  { id: 'básico', label: 'Básico', color: 'bg-blue-100 text-blue-800' },
  { id: 'conceitos', label: 'Conceitos', color: 'bg-green-100 text-green-800' },
  { id: 'uso', label: 'Como Usar', color: 'bg-yellow-100 text-yellow-800' },
  { id: 'features', label: 'Funcionalidades', color: 'bg-purple-100 text-purple-800' },
  { id: 'estratégias', label: 'Estratégias', color: 'bg-red-100 text-red-800' },
] as const