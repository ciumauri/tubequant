"""SEO Extraction Prompts Repository - Centralized prompt management"""

class SeoPrompts:
    """Repository for SEO extraction prompts"""
    
    WEALTH_BUILDING_TEMPLATE = """
In this video, you'll learn:
• [First key learning point]
• [Second key learning point] 
• [Third key learning point]
• [Fourth key learning point]

[Main content with detailed explanations]

Comment below what you found most helpful and subscribe for more content like this!
"""

    SEO_EXTRACTION_PROMPT = """
### ROLE: YOUTUBE SEO ANALYST ###
Analise o texto abaixo e extraia o DNA de SEO para o YouTube Studio.

REGRAS CRÍTICAS:
1. Foque APENAS no conteúdo real presente no texto
2. NÃO invente informações que não estão no texto
3. Extraia palavras-chave que realmente aparecem no conteúdo
4. Os títulos devem refletir o valor real do vídeo
5. A descrição deve seguir o padrão Wealth-Building

TEXTO: {text}

SAÍDA (JSON):
{{
    "primary_keyword": "O termo mais forte para busca presente no texto",
    "viral_titles": [
        "Título 1 (Choque/Controvérsia baseado no texto)",
        "Título 2 (Lista/How-to baseado no texto)", 
        "Título 3 (Busca/Keyword baseado no texto)"
    ],
    "youtube_description": "Use o modelo Wealth-Building com 4 bullets 'In this video, you'll learn:' baseados no conteúdo real",
    "tags": "15 termos separados por vírgula, todos presentes no texto",
    "chapters": "Formato 0:00 Título (Baseado nos tópicos reais do texto)",
    "hashtags": ["#hashtag1", "#hashtag2", "#hashtag3"]
}}
"""

    @classmethod
    def get_seo_extraction_prompt(cls, text: str) -> str:
        """Get SEO extraction prompt with text"""
        # Limit text to avoid token overflow
        limited_text = text[:4000] if len(text) > 4000 else text
        return cls.SEO_EXTRACTION_PROMPT.format(text=limited_text)
    
    @classmethod
    def get_wealth_building_template(cls) -> str:
        """Get Wealth-Building description template"""
        return cls.WEALTH_BUILDING_TEMPLATE
