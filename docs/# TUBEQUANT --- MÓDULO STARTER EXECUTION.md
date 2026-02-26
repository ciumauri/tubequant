# TUBEQUANT --- MÓDULO STARTER EXECUTION

## Documento Técnico para Implementação (Cursor-Ready)

---

# 1. OBJETIVO

Implementar o módulo Starter Execution responsável por:

- Geração de Roteiros com IA
- Otimização SEO para YouTube
- Geração de Ideias
- Engine de Keywords
- Gerador de Prompt para Thumbnail

Este módulo é separado do módulo analítico (scoring).

Execution ≠ Analytics.

---

# 2. ESTRUTURA DE ARQUITETURA

apps/api/app/

starter_execution/ domain/ services/ script_generator_service.ts
seo_optimizer_service.ts keyword_engine_service.ts
idea_generator_service.ts thumbnail_prompt_service.ts

application/ use_cases/ generate_script.ts optimize_seo.ts
generate_ideas.ts suggest_keywords.ts generate_thumbnail_prompt.ts

infrastructure/ llm/ openai_provider.ts repositories/
execution_repository.ts

api/ execution_router.ts

Regras: - Services não podem importar FastAPI - Services não podem
importar banco diretamente - Endpoints chamam apenas use_cases

---

# 3. SCRIPT GENERATOR SERVICE

## Input DTO

{ niche: string subniche: string format: "short" \| "long"
duration_minutes: number language: string tone: "educational" \|
"storytelling" \| "viral" }

## Output DTO

{ hook: string intro: string main_sections: string\[\] retention_loops:
string\[\] call_to_action: string title_suggestions: string\[\] tags:
string\[\] }

## Regras

- Resposta obrigatoriamente em JSON estruturado
- Utilizar prompt baseado em:
  - Psicologia da atenção
  - Estrutura Hook → Desenvolvimento → CTA
- Nunca retornar texto solto

---

# 4. SEO OPTIMIZER SERVICE

Funções:

generateTitle() generateDescription() generateTags() generateHashtags()

## Regras de Título

- Keyword principal no início
- Máximo 60 caracteres
- Incluir elemento de curiosidade ou benefício

## Regras de Descrição

- Primeiras 2 linhas com palavra-chave
- Incluir timestamps
- Incluir CTA
- Incluir hashtags no final

---

# 5. KEYWORD ENGINE SERVICE (V1)

Estratégia inicial:

- Usar autocomplete do YouTube
- Usar Google Suggest
- Calcular dificuldade estimada

## Difficulty Formula

difficulty = log(total_videos) + average_channel_size

## Output

{ keyword: string variations: string\[\] estimated_difficulty: number
opportunity_score: number }

---

# 6. IDEA GENERATOR SERVICE

Fluxo:

1.  Recebe keyword
2.  Expande em clusters
3.  Ordena por opportunity_score
4.  Retorna 20 ideias estruturadas

## Output

{ title: string hook_angle: string format: string estimated_difficulty:
number opportunity_score: number }

---

# 7. THUMBNAIL PROMPT SERVICE

Não gera imagem.

Gera prompt estruturado:

{ visual_style: string emotion: string subject: string color_scheme:
string short_text_overlay: string }

---

# 8. ENDPOINTS

POST /execution/script POST /execution/seo POST /execution/ideas POST
/execution/keywords POST /execution/thumbnail

Todos endpoints devem:

- Validar DTO
- Chamar use_case
- Retornar JSON padronizado

---

# 9. CRITÉRIOS DE SUCESSO

Após implementação deve ser possível:

1.  Gerar roteiro completo estruturado
2.  Gerar título, descrição e tags otimizadas
3.  Obter 20 ideias ranqueadas
4.  Obter sugestão de keywords com dificuldade
5.  Gerar prompt profissional para thumbnail

---

# 10. ORDEM DE IMPLEMENTAÇÃO

Fase 1: - Script Generator - SEO Optimizer

Fase 2: - Keyword Engine - Idea Generator

Fase 3: - Thumbnail Prompt - Integração completa

---

# 11. OBSERVAÇÃO IMPORTANTE

Execution module deve ser desacoplado do scoring module.

Analytics permanece independente. Execution consome dados do analytics,
mas não depende estruturalmente dele.

---

FIM DO DOCUMENTO
