# 🚀 Plano de Integração: LLM Multi-Provider + Starter AI

## 📋 **Visão Geral**

Integrar o sistema de LLMs configuráveis com o Starter AI para permitir geração de conteúdo (scripts, títulos, ideias) usando os provedores configurados pelo usuário.

## 🎯 **Objetivos**

1. ✅ Permitir seleção de provedor LLM no Starter AI
2. ✅ Implementar geração de scripts com LLM configurado
3. ✅ Implementar geração de títulos otimizados
4. ✅ Implementar geração de ideias virais
5. ✅ Interface unificada e intuitiva

## 📁 **Arquivos a Modificar/Criar**

### Frontend
- `apps/web/lib/api/starter.ts` - Adicionar endpoints LLM
- `apps/web/components/dashboard/starter-wizard.tsx` - Integrar LLM
- `apps/web/components/dashboard/llm-content-generator.tsx` - Novo componente
- `apps/web/components/dashboard/content-generation-panel.tsx` - Novo componente

### Backend (já existem, precisam apenas ser conectados)
- `/api/llm/generate-script` ✅
- `/api/llm/generate-titles` ✅  
- `/api/llm/generate-ideas` ✅

## 🔄 **Fluxo de Implementação**

### Fase 1: API Client Functions
1. Adicionar tipos TypeScript para geração de conteúdo
2. Implementar funções API: `generateScript()`, `generateTitles()`, `generateIdeas()`
3. Integrar com sistema de autenticação

### Fase 2: Componente de Geração
1. Criar `LLMContentGenerator` - interface unificada
2. Adicionar seleção de provedor/modelo
3. Implementar forms para cada tipo de geração

### Fase 3: Integração Starter Wizard
1. Modificar wizard para incluir passo de geração de conteúdo
2. Adicionar seletor de LLM configurado
3. Integrar com plano de conteúdo existente

### Fase 4: UI/UX Refinamento
1. Melhorar experiência do usuário
2. Adicionar loading states
3. Implementar error handling
4. Adicionar preview de conteúdo gerado

## 🛠️ **Estrutura Técnica**

### Novos Types
```typescript
interface ScriptGenerationRequest {
  niche: string
  subniche: string
  duration_minutes: number
  style: string
  provider?: string
  model?: string
}

interface TitleGenerationRequest {
  topic: string
  niche: string
  target_audience?: string
  keywords?: string[]
  count?: number
  provider?: string
  model?: string
}

interface IdeaGenerationRequest {
  niche: string
  subniche: string
  content_type: string
  count?: number
  provider?: string
  model?: string
}
```

### Novos Components
1. **LLMContentGenerator** - Componente principal
2. **ScriptGenerator** - Geração de scripts
3. **TitleGenerator** - Geração de títulos
4. **IdeaGenerator** - Geração de ideias
5. **ProviderSelector** - Seleção de provedor

## 📊 **Priority Matrix**

| Feature | Priority | Effort | Impact |
|----------|----------|--------|---------|
| Script Generation | 🔴 High | Medium | High |
| Provider Selection | 🔴 High | Low | High |
| Title Generation | 🟡 Medium | Low | Medium |
| Idea Generation | 🟡 Medium | Low | Medium |
| Content Preview | 🟢 Low | High | Medium |

## 🎯 **MVP (Minimum Viable Product)**

1. ✅ Selecionar provedor LLM configurado
2. ✅ Gerar script básico para vídeo
3. ✅ Exibir resultado formatado
4. ✅ Salvar no plano de conteúdo

## 🚀 **Implementation Start**

**Começando pela Fase 1: API Client Functions**
