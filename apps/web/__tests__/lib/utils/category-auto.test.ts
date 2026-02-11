/**
 * Testes do utilitário de categorização automática de canais
 */
import {
  autoCategorizeChannel,
  isValidCategory,
  getSuggestedCategories,
} from '@/lib/utils/category-auto';

describe('category-auto', () => {
  describe('autoCategorizeChannel', () => {
    it('retorna Gaming para texto com gaming/gameplay', () => {
      expect(autoCategorizeChannel('Canal de Gaming')).toBe('Gaming');
      expect(autoCategorizeChannel('Gameplay de Minecraft', 'vídeos de jogo')).toBe('Gaming');
      expect(autoCategorizeChannel('LOL e Valorant')).toBe('Gaming');
    });

    it('retorna Tecnologia para texto com tech/programação', () => {
      expect(autoCategorizeChannel('Tech Reviews')).toBe('Tecnologia');
      expect(autoCategorizeChannel('Aprendendo Python e JavaScript')).toBe('Tecnologia');
      expect(autoCategorizeChannel('Canal sobre programação e software')).toBe('Tecnologia');
    });

    it('retorna Finanças para texto com investimento/dinheiro', () => {
      expect(autoCategorizeChannel('Investimentos e Bolsa')).toBe('Finanças');
      expect(autoCategorizeChannel('Como investir seu dinheiro')).toBe('Finanças');
    });

    it('retorna IA Generativa para texto com chatgpt/midjourney', () => {
      expect(autoCategorizeChannel('Chat GPT e prompts')).toBe('IA Generativa');
      expect(autoCategorizeChannel('Midjourney e DALL-E')).toBe('IA Generativa');
      expect(autoCategorizeChannel('Stable diffusion e prompt engineering')).toBe('IA Generativa');
    });

    it('retorna Educação para texto com curso/aula/estudo', () => {
      expect(autoCategorizeChannel('Aulas de matemática e português')).toBe('Educação');
      expect(autoCategorizeChannel('Canal para estudar para o ENEM')).toBe('Educação');
      expect(autoCategorizeChannel('Curso de filosofia e literatura')).toBe('Educação');
    });

    it('retorna Saúde para texto com fitness/academia/saúde', () => {
      expect(autoCategorizeChannel('Academia e musculação')).toBe('Saúde');
      expect(autoCategorizeChannel('Dieta e nutrição')).toBe('Saúde');
      expect(autoCategorizeChannel('Saúde e bem-estar')).toBe('Saúde');
    });

    it('retorna Culinária para texto com receita/cozinha', () => {
      expect(autoCategorizeChannel('Receitas de bolo')).toBe('Culinária');
      expect(autoCategorizeChannel('Cozinha e chef')).toBe('Culinária');
      expect(autoCategorizeChannel('Comida e culinária')).toBe('Culinária');
    });

    it('retorna Renda Extra Online para texto com freelancer/marketing digital', () => {
      expect(autoCategorizeChannel('Trabalhar em casa e freelancer')).toBe('Renda Extra Online');
      expect(autoCategorizeChannel('Dropshipping e afiliados')).toBe('Renda Extra Online');
      expect(autoCategorizeChannel('Home office e ganhando online')).toBe('Renda Extra Online');
    });

    it('retorna null quando não há correspondência', () => {
      expect(autoCategorizeChannel('Canal aleatório')).toBeNull();
      expect(autoCategorizeChannel('Vlogs do dia a dia')).toBeNull();
    });

    it('usa descrição quando fornecida', () => {
      expect(autoCategorizeChannel('Título genérico', 'Descrição sobre gaming e gameplay')).toBe('Gaming');
      expect(autoCategorizeChannel('Sem palavras-chave', 'Aqui tem tecnologia e programação')).toBe('Tecnologia');
    });

    it('retorna categoria customizada quando padrão extraído (sufixo tech/gaming etc)', () => {
      // "MeuTech" não é palavra "tech" sozinha; extractCustomCategory captura \w+tech -> "meutech" -> "Meu"
      const result = autoCategorizeChannel('Canal MeuTech Brasil');
      expect(result).toBe('Meu');
    });

    it('retorna null quando extração customizada resulta em string muito curta', () => {
      // "abgaming" gera "Ab" (length 2) após replace; não é retornado
      expect(autoCategorizeChannel('abgaming')).toBeNull();
    });
  });

  describe('isValidCategory', () => {
    it('retorna true para string não vazia', () => {
      expect(isValidCategory('Tecnologia')).toBe(true);
      expect(isValidCategory('Gaming')).toBe(true);
      expect(isValidCategory('a')).toBe(true);
    });

    it('retorna false para string vazia ou só espaços', () => {
      expect(isValidCategory('')).toBe(false);
      expect(isValidCategory('   ')).toBe(false);
    });
  });

  describe('getSuggestedCategories', () => {
    it('retorna lista de categorias sugeridas', () => {
      const categories = getSuggestedCategories();
      expect(Array.isArray(categories)).toBe(true);
      expect(categories).toContain('Tecnologia');
      expect(categories).toContain('Finanças');
      expect(categories).toContain('Gaming');
      expect(categories).toContain('Saúde');
      expect(categories).toContain('Educação');
      expect(categories).toContain('Culinária');
      expect(categories).toContain('IA Generativa');
      expect(categories).toContain('Renda Extra Online');
      expect(categories.length).toBe(8);
    });
  });
});
