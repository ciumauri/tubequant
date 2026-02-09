/**
 * Utilitário para categorização automática de canais
 */

const SUGGESTED_CATEGORIES = [
  'Tecnologia',
  'Finanças', 
  'Gaming',
  'Saúde',
  'Educação',
  'Culinária',
  'IA Generativa',
  'Renda Extra Online',
] as const;

type Category = typeof SUGGESTED_CATEGORIES[number];

/**
 * Categoriza automaticamente um canal baseado no título e descrição
 */
export function autoCategorizeChannel(title: string, description?: string): Category | null {
  const text = `${title} ${description || ''}`.toLowerCase();
  
  // Gaming - palavras-chave mais específicas primeiro
  if (/\b(gaming|game|jogo|jogar|gameplay|play|plays|gamer|gamers|minecraft|fortnite|lol|league of legends|valorant|cs:go|counter strike|fifa|pes|call of duty|cod|free fire|roblox|among us|fall guys|rocket league|overwatch|apex|pubg|mobile legends|clash royale|clash of clans|pokémon|pokemon|zelda|mario|sonic|xbox|playstation|ps5|ps4|nintendo|steam|epic games)\b/i.test(text)) {
    return 'Gaming';
  }
  
  // Tecnologia
  if (/\b(tech|tecnologia|computador|pc|smartphone|celular|android|ios|iphone|mac|windows|linux|programação|programar|codigo|software|app|aplicativo|ia|inteligência artificial|machine learning|data science|python|javascript|react|node|blockchain|bitcoin|cryptocurrency|crypto|nft|web3|metaverso|virtual reality|vr|augmented reality|ar|iot|internet of things|cloud|aws|azure|google|apple|microsoft|tesla|spacex|elon musk|startup|inovação|digital|tecnológico)\b/i.test(text)) {
    return 'Tecnologia';
  }
  
  // Finanças
  if (/\b(dinheiro|financeiro|finanças|investimento|investir|bolsa|ação|ações|renda|rendimento|poupança|banco|cartão|crédito|débito|emprestimo|financiamento|imposto|taxa|cotação|dólar|euro|bitcoin|criptomoeda|trading|trade|day trade|swing trade|forex|mercado financeiro|economia|negócios|empreendedorismo|empreendedor|negócio|lucro|preço|custo|orçamento|gasto|despesa|economizar|poupar)\b/i.test(text)) {
    return 'Finanças';
  }
  
  // IA Generativa
  if (/\b(chat gpt|chatgpt|gpt-4|gpt4|midjourney|dall-e|dalle|stable diffusion|ia generativa|gerative ai|artificial intelligence|machine learning|deep learning|neural network|prompt engineering|prompts|ai art|ai image|ai text|ai content|automation|automação|bot|chatbot|assistente virtual)\b/i.test(text)) {
    return 'IA Generativa';
  }
  
  // Educação
  if (/\b(aula|curso|escola|faculdade|universidade|estudo|estudar|aprender|ensino|educação|professor|aluno|matemática|português|história|geografia|ciências|biologia|química|física|inglês|espanhol|idioma|língua|gramática|literatura|filosofia|sociologia|psicologia|pedagogia|didática|vestibular|enem|concurso|prova|teste|exame|certificação|diploma|graduação|pós|mestrado|doutorado|phd)\b/i.test(text)) {
    return 'Educação';
  }
  
  // Saúde
  if (/\b(saúde|saude|médico|medicina|hospital|remédio|tratamento|doença|exercício|academia|fitness|musculação|dieta|nutrição|nutricionista|psicólogo|terapia|bem-estar|bem estar|qualidade de vida|prevenção|vacina|cirurgia|consulta|exame|sangue|pressão|coração|câncer|cancer|diabetes|obesidade|emagrecer|perder peso|ganhar peso|massa muscular|alongamento|corrida|correr|caminhada|yoga|meditação|meditação)\b/i.test(text)) {
    return 'Saúde';
  }
  
  // Culinária
  if (/\b(cozinha|cozinhar|receita|receitas|comida|alimento|alimentos|culinária|chef|prato|pratos|sobremesa|sobremesas|bolo|bolos|torta|tortas|pizza|pizzas|hambúrguer|hamburguer|salada|saladas|sopa|sopas|massa|massas|arroz|feijão|carne|frango|peixe|vegetais|frutas|legumes|tempero|temperos|forno|fogão|panela|faca|cutelo|mistura|bater|fritar|assar|cozido|cozidos|grelhado|grelhados)\b/i.test(text)) {
    return 'Culinária';
  }
  
  // Renda Extra Online
  if (/\b(renda extra|dinheiro extra|ganhando online|trabalhar em casa|home office|freelancer|freelance|remoto|home based|online|digital|negócio online|vender online|e-commerce|e commerce|dropshipping|afiliado|marketing digital|social media|mídia social|instagram|facebook|tiktok|youtube|monetização|ganhar dinheiro|fazer dinheiro|receber dinheiro|pagamento online|venda digital|produto digital|infoproduto|curso online|ebook|livro digital)\b/i.test(text)) {
    return 'Renda Extra Online';
  }
  
  return null;
}

/**
 * Verifica se uma categoria é válida
 */
export function isValidCategory(category: string): category is Category {
  return SUGGESTED_CATEGORIES.includes(category as Category);
}

/**
 * Retorna todas as categorias sugeridas
 */
export function getSuggestedCategories(): readonly Category[] {
  return SUGGESTED_CATEGORIES;
}
