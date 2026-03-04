# 🤖 ENGINE DE MODELAGEM DE CONTEÚDO — TubeQuant

Documento mestre de rastreamento da implementação do sistema de **Modelagem Guiada de Roteiros Virais**.

> **Convenção de status:**
> - ✅ Concluído
> - 🔄 Em andamento
> - ⬜ Pendente

---

## Contexto

O fluxo atual de criação de vídeos (dias 9–18 do roadmap) gera conteúdo genérico via IA sem referência a vídeos de sucesso. A modelagem resolve isso: em vez de inventar uma ideia do zero, a IA usa um **vídeo Outlier já favoritado pelo usuário** como molde estrutural, garantindo que o conteúdo criado siga padrões de retenção comprovados pelo algoritmo do YouTube.

---

## O que já existe (não reimplementar)

### Banco de dados
- ✅ Tabela `user_launch_outlier_favorites` com campos: `video_id`, `title`, `thumbnail_url`, `channel_title`, `view_count_text`, `published_time_text`
- ✅ Índice único `(user_id, launch_id, video_id)`
- ✅ Model SQLAlchemy: `UserLaunchOutlierFavorite` em `apps/api/app/models/niche.py`
- ✅ Tabela `user_video_ideas` com campos: `id`, `user_id`, `title`, `description`, `niche_id`, `subniche_id`, `selected_for_day`
- ✅ Tabela `user_launches` com `content_plan_id` ligado ao plano de 10 dias

### Endpoints backend existentes
- ✅ `GET  /launches/{launch_id}/outlier-favorites` → lista favoritos
- ✅ `POST /launches/{launch_id}/outlier-favorites/{video_id}` → toggle favorite
- ✅ `POST /api/llm/generate-script` — aceita `niche`, `subniche`, `topic`, `idea_description`, `style`, `duration_minutes`
- ✅ `POST /api/llm/generate-titles` — aceita `topic`, `niche`, `subniche`, `count`
- ✅ `POST /api/llm/generate-ideas` — aceita `niche`, `subniche`, `content_type`, `count`
- ✅ `POST /api/llm/generate` — endpoint genérico de geração
- ✅ `POST /content-plan/{plan_id}/days/{day_number}/generate-ideas` — gera e persiste 3 ideias por dia
- ✅ `POST /content-plan/{plan_id}/days/{day_number}/generate-scripts` — gera e persiste 3 roteiros por dia

### Frontend existente
- ✅ `getOutlierFavorites(launchId)` em `apps/web/lib/api/starter.ts`
- ✅ `toggleOutlierFavorite(launchId, videoId, meta?)` em `apps/web/lib/api/starter.ts`
- ✅ Interface `OutlierFavoriteItem` em `apps/web/lib/api/starter.ts`
- ✅ `generateVideoScript()`, `generateVideoTitles()`, `generateVideoIdeas()` em `apps/web/lib/api/starter.ts`
- ✅ Componentes `script-generator.tsx`, `title-generator.tsx`, `idea-generator.tsx` em `apps/web/components/dashboard/llm/`
- ✅ Roadmap dias 9–18 com `action_type === 'video_execution'` em `apps/web/app/dashboard/my-launch/page.tsx`

### Use Cases existentes (padrão: `class XxxUseCase` + `execute()`)
- ✅ `generate_video_ideas.py`
- ✅ `generate_content_plan.py`
- ✅ `update_plan_day_content.py`
- ✅ `get_content_plan_by_id.py`
- ✅ `list_video_ideas.py`
- ✅ `set_video_idea_selection.py`

---

## O que será implementado

### Visão geral do fluxo novo (dias 9–18)

```
[Usuário entra no Dia N]
       ↓
[1. Seleciona vídeo Outlier de referência]  ← NOVO
       ↓
[2. Escolhe Estilo de Gancho (1 de 5)]      ← NOVO
       ↓
[3. Clica "Gerar Ideias Modeladas"]         ← ATUALIZADO (passa referência)
       ↓
[4. Clica "Gerar Roteiros Modelados"]       ← ATUALIZADO (passa referência + gancho)
       ↓
[5. Roteiro exibido em blocos estruturados] ← NOVO
   [GANCHO] [DESENVOLVIMENTO] [CONTEÚDO PRINCIPAL] [FECHAMENTO]
       ↓
[6. Botão "Remodelar com outro Gancho"]     ← NOVO
       ↓
[7. CTR Advisor: validar título + thumb]    ← NOVO
```

---

## FASE 1 — Backend: Schemas e Constantes

### 1.1 — Adicionar campos de modelagem em `apps/api/app/api/llm.py`

**Status:** ⬜

**Arquivo:** `apps/api/app/api/llm.py`

**Mudanças em `ScriptGenerationRequest` (adicionar campos opcionais):**
```python
reference_video_title: Optional[str] = Field(None, description="Título do Outlier de referência para modelagem")
reference_video_id: Optional[str] = Field(None, max_length=16, description="ID do vídeo Outlier de referência")
hook_style: Optional[str] = Field(None, pattern="^(negativo|descoberta|contra_intuitivo|beneficio|pergunta)$")
```

**Mudanças em `TitleGenerationRequest` (adicionar campos opcionais):**
```python
reference_video_title: Optional[str] = Field(None)
hook_style: Optional[str] = Field(None)
```

**Constante `HOOK_TEMPLATES` (adicionar no topo do arquivo, após imports):**
```python
HOOK_TEMPLATES: dict[str, str] = {
    "negativo":         "Pare de [Ação Comum] se não quiser destruir o seu [Resultado].",
    "descoberta":       "Eu testei [X] por [Tempo] e o que eu descobri vai mudar a forma como você vê [Nicho].",
    "contra_intuitivo": "Todo mundo diz para fazer [A], mas é exatamente por isso que você está falhando. O segredo é [B].",
    "beneficio":        "Neste vídeo, vou mostrar como saí de [A] para [B] com uma técnica simples.",
    "pergunta":         "Você já se perguntou por que [Resultado Grande] acontece enquanto o seu canal está travado?",
}
```

---

### 1.2 — Novo schema `CTRAdvisorRequest` / `CTRAdvisorResponse`

**Status:** ⬜

**Arquivo:** `apps/api/app/api/llm.py`

```python
class CTRAdvisorRequest(BaseModel):
    title: str = Field(..., min_length=3, max_length=200)
    niche: str
    subniche: Optional[str] = None
    hook_style: Optional[str] = None
    reference_video_title: Optional[str] = None
    provider: Optional[str] = None
    model: Optional[str] = None

class CTRAdvisorResponse(BaseModel):
    score: int = Field(..., ge=0, le=100, description="Nota geral de potencial viral (0-100)")
    clarity: int = Field(..., ge=0, le=10)
    curiosity: int = Field(..., ge=0, le=10)
    emotion: int = Field(..., ge=0, le=10)
    improved_title: str
    thumbnail_concept: str
    thumbnail_text: str = Field(..., description="Máximo 3 palavras para a thumbnail")
    feedback: str
```

---

## FASE 2 — Backend: Prompts de Modelagem

### 2.1 — Atualizar prompt do `generate_video_script`

**Status:** ⬜

**Arquivo:** `apps/api/app/api/llm.py`, função `generate_video_script`

**Lógica:** se `reference_video_title` presente, injeta contexto de modelagem no prompt:

```python
modeling_block = ""
if request_data.reference_video_title:
    hook_template = HOOK_TEMPLATES.get(request_data.hook_style or "", "")
    hook_instruction = f"\nEstilo de Gancho obrigatório: '{request_data.hook_style}'\nTemplate: {hook_template}" if hook_template else ""
    modeling_block = f"""
MODO DE MODELAGEM ATIVADO:
- Baseie a ESTRUTURA LÓGICA neste vídeo de sucesso: "{request_data.reference_video_title}"
- NÃO copie o conteúdo; copie a espinha dorsal (como o criador organiza as informações).{hook_instruction}
- Use PUNCHLINE (quebra de padrão ou curiosidade) a cada ~30 segundos.
- CTA no final deve criar loop para o próximo vídeo.
"""

prompt = f"""
{modeling_block}
{language_instruction}
...
ESTRUTURE o roteiro OBRIGATORIAMENTE nestes 4 blocos com os marcadores exatos:
[GANCHO]
(primeiros 45 segundos — use o estilo de gancho escolhido)

[DESENVOLVIMENTO]
(contexto e credibilidade — ~60 segundos)

[CONTEÚDO PRINCIPAL]
(3 pontos principais com PUNCHLINE entre eles)

[FECHAMENTO]
(CTA conectando ao próximo vídeo)
"""
```

---

### 2.2 — Atualizar prompt do `generate_video_titles`

**Status:** ⬜

**Arquivo:** `apps/api/app/api/llm.py`, função `generate_video_titles`

**Lógica:** se `reference_video_title` presente, instrui a IA a manter o gatilho mental do original:

```python
modeling_block = ""
if request_data.reference_video_title:
    modeling_block = f"""
MODELAGEM DE TÍTULO:
- Analise o gatilho mental do título original: "{request_data.reference_video_title}"
- Mantenha o mesmo tipo de gatilho (Curiosidade / Medo / Ganho / Autoridade) adaptado ao nicho "{niche}".
- NÃO copie palavras do original; copie a estrutura psicológica.
"""
```

---

### 2.3 — Novo endpoint `POST /api/llm/ctr-advisor`

**Status:** ⬜

**Arquivo:** `apps/api/app/api/llm.py`

```python
@router.post("/ctr-advisor", response_model=CTRAdvisorResponse)
def analyze_ctr(
    request_data: CTRAdvisorRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Analisa o potencial de clique de um título e sugere conceito de thumbnail."""
```

**Prompt:**
```python
prompt = f"""
Analise este título de YouTube para o nicho "{request_data.niche}": "{request_data.title}"

Avalie em JSON com EXATAMENTE estas chaves:
{{
  "score": <0-100, nota geral de potencial viral>,
  "clarity": <0-10, o espectador entende o que vai ganhar?>,
  "curiosity": <0-10, o título esconde a entrega principal criando lacuna de curiosidade?>,
  "emotion": <0-10, uso de palavras de poder: Poderoso, Erro, Segredo, Finalmente, Nunca>,
  "improved_title": "<versão melhorada do título, máx 60 chars>",
  "thumbnail_concept": "<elemento visual central sugerido, ex: seta vermelha apontando para gráfico>",
  "thumbnail_text": "<máximo 3 palavras para escrever na thumbnail>",
  "feedback": "<1 parágrafo explicando os pontos fortes e fracos>"
}}

Responda APENAS com o JSON válido, sem texto antes ou depois.
"""
```

**Parser de resposta:** `json.loads(result["content"])` com fallback para regex se o modelo incluir markdown.

---

## FASE 3 — Backend: Endpoints de Geração por Dia com Modelagem

### 3.1 — Atualizar `POST /content-plan/{plan_id}/days/{day_number}/generate-ideas`

**Status:** ⬜

**Arquivo:** `apps/api/app/api/starter.py`

**Body request (novo schema `GenerateDayIdeasRequest`):**
```python
class GenerateDayIdeasRequest(BaseModel):
    reference_video_id: Optional[str] = None
    reference_video_title: Optional[str] = None
    hook_style: Optional[str] = Field(None, pattern="^(negativo|descoberta|contra_intuitivo|beneficio|pergunta)$")
```

Passar `reference_video_title` e `hook_style` para `generate_video_ideas_impl`.

---

### 3.2 — Atualizar `POST /content-plan/{plan_id}/days/{day_number}/generate-scripts`

**Status:** ⬜

**Arquivo:** `apps/api/app/api/starter.py`

**Body request (novo schema `GenerateDayScriptsRequest`):**
```python
class GenerateDayScriptsRequest(BaseModel):
    reference_video_id: Optional[str] = None
    reference_video_title: Optional[str] = None
    hook_style: Optional[str] = Field(None, pattern="^(negativo|descoberta|contra_intuitivo|beneficio|pergunta)$")
```

Passar `reference_video_title` e `hook_style` para `generate_script_impl`.

---

### 3.3 — Use Case: `GenerateModeledScriptUseCase`

**Status:** ⬜

**Arquivo a criar:** `apps/api/app/starter/application/use_cases/generate_modeled_script.py`

```python
"""Use case: gera roteiro modelado a partir de um vídeo Outlier de referência."""
from sqlalchemy.orm import Session
from typing import Optional
from app.api.llm import HOOK_TEMPLATES

class GenerateModeledScriptUseCase:
    """Gera roteiro estruturado em 4 blocos usando vídeo Outlier como molde."""

    def __init__(self, db: Session):
        self._db = db

    def execute(
        self,
        user_id: str,
        niche: str,
        subniche: str,
        topic: str,
        reference_video_title: Optional[str] = None,
        hook_style: Optional[str] = None,
        duration_minutes: int = 10,
        language: str = "pt-br",
    ) -> dict:
        """
        Retorna dict com 'script' dividido em blocos e 'metadata'.
        O script contém os marcadores [GANCHO], [DESENVOLVIMENTO],
        [CONTEÚDO PRINCIPAL], [FECHAMENTO].
        """
        ...
```

---

## FASE 4 — Frontend: Interfaces TypeScript

### 4.1 — Atualizar interfaces em `apps/web/lib/api/starter.ts`

**Status:** ⬜

```typescript
// Adicionar em ScriptGenerationRequest:
reference_video_title?: string
reference_video_id?: string
hook_style?: HookStyle

// Adicionar em TitleGenerationRequest:
reference_video_title?: string
hook_style?: HookStyle

// Novo type:
export type HookStyle =
  | 'negativo'
  | 'descoberta'
  | 'contra_intuitivo'
  | 'beneficio'
  | 'pergunta'

// Novo interface:
export interface CTRAdvisorRequest {
  title: string
  niche: string
  subniche?: string
  hook_style?: HookStyle
  reference_video_title?: string
}

export interface CTRAdvisorResponse {
  score: number
  clarity: number
  curiosity: number
  emotion: number
  improved_title: string
  thumbnail_concept: string
  thumbnail_text: string
  feedback: string
}

// Nova função:
export async function analyzeCTR(request: CTRAdvisorRequest): Promise<CTRAdvisorResponse>

// Atualizar GenerateDayIdeasRequest / GenerateDayScriptsRequest (se houver body):
export interface GenerateDayModelingContext {
  reference_video_id?: string
  reference_video_title?: string
  hook_style?: HookStyle
}
```

---

### 4.2 — Constante de labels dos ganchos no frontend

**Status:** ⬜

**Arquivo:** `apps/web/lib/api/starter.ts` ou arquivo separado `apps/web/lib/hook-templates.ts`

```typescript
export const HOOK_LABELS: Record<HookStyle, { label: string; template: string; description: string }> = {
  negativo: {
    label: 'Resultado Negativo',
    template: 'Pare de [Ação] se não quiser destruir o seu [Resultado].',
    description: 'O cérebro reage 3x mais rápido ao medo de perda',
  },
  descoberta: {
    label: 'Descoberta Acidental',
    template: 'Eu testei [X] por [Tempo] e o que descobri vai mudar tudo.',
    description: 'Cria autoridade — você fez o trabalho duro por eles',
  },
  contra_intuitivo: {
    label: 'Contra-Intuitivo',
    template: 'Todo mundo diz [A], mas o segredo real é [B].',
    description: 'Desafia o senso comum e cria loop de curiosidade',
  },
  beneficio: {
    label: 'Benefício Imediato',
    template: 'Como saí de [A] para [B] com uma técnica simples.',
    description: 'Promessa clara com prova social nos primeiros 5s',
  },
  pergunta: {
    label: 'Pergunta Provocativa',
    template: 'Você já se perguntou por que [Resultado] acontece?',
    description: 'Força o espectador a responder mentalmente — loop aberto',
  },
}
```

---

## FASE 5 — Frontend: UI nos dias de vídeo (`my-launch/page.tsx`)

### 5.1 — Estado de modelagem por dia

**Status:** ⬜

**Arquivo:** `apps/web/app/dashboard/my-launch/page.tsx`

Adicionar estados:
```typescript
// Mapa: dayNumber → videoId selecionado como referência
const [selectedOutlierRef, setSelectedOutlierRef] = useState<Record<number, string>>({})
// Mapa: dayNumber → hook style selecionado
const [selectedHookStyle, setSelectedHookStyle] = useState<Record<number, HookStyle>>({})
// Lista de favoritos do launch
const [outlierFavorites, setOutlierFavorites] = useState<OutlierFavoriteItem[]>([])

// Carregar favoritos + restaurar seleções do localStorage
useEffect(() => {
  if (!launchId) return
  getOutlierFavorites(launchId).then(res => setOutlierFavorites(res.videos ?? []))
  const savedRefs  = localStorage.getItem(`outlierRefs_${launchId}`)
  const savedHooks = localStorage.getItem(`hookStyles_${launchId}`)
  if (savedRefs)  setSelectedOutlierRef(JSON.parse(savedRefs))
  if (savedHooks) setSelectedHookStyle(JSON.parse(savedHooks))
}, [launchId])
```

---

### 5.2 — Seletor de vídeo de referência (dentro do card de cada dia)

**Status:** ⬜

Aparece no início do card `day_N_video`, antes de "Gerar Ideias":

```tsx
{/* Seção: Vídeo de Referência */}
<div className="mb-4 rounded-lg border border-border bg-muted/20 p-3">
  <p className="text-xs font-medium text-foreground mb-2">
    🎯 Vídeo de referência (Outlier)
  </p>
  {outlierFavorites.length === 0 ? (
    <p className="text-xs text-muted-foreground">
      Favorite vídeos Outliers no Explorador para usar como referência.
    </p>
  ) : (
    <div className="flex flex-wrap gap-2">
      {outlierFavorites.map(fav => (
        <button
          key={fav.video_id}
          onClick={() => handleSelectOutlierRef(task.day_number, fav)}
          className={cn(
            'flex items-center gap-2 rounded-lg border px-2 py-1.5 text-xs transition-colors',
            selectedOutlierRef[task.day_number] === fav.video_id
              ? 'border-brand bg-brand/10 text-brand'
              : 'border-border bg-surface text-foreground hover:border-brand'
          )}
        >
          {fav.thumbnail_url && (
            <img src={fav.thumbnail_url} className="size-8 rounded object-cover shrink-0" />
          )}
          <span className="max-w-[140px] truncate">{fav.title}</span>
        </button>
      ))}
    </div>
  )}
</div>
```

---

### 5.3 — Seletor de Estilo de Gancho

**Status:** ⬜

Aparece após selecionar o vídeo de referência:

```tsx
{selectedOutlierRef[task.day_number] && (
  <div className="mb-4 rounded-lg border border-border bg-muted/20 p-3">
    <p className="text-xs font-medium text-foreground mb-2">
      🪝 Estilo de Gancho
    </p>
    <div className="flex flex-wrap gap-2">
      {(Object.entries(HOOK_LABELS) as [HookStyle, typeof HOOK_LABELS[HookStyle]][]).map(([key, val]) => (
        <button
          key={key}
          onClick={() => handleSelectHookStyle(task.day_number, key)}
          title={val.description}
          className={cn(
            'rounded-full border px-3 py-1 text-xs transition-colors',
            selectedHookStyle[task.day_number] === key
              ? 'border-brand bg-brand/10 text-brand font-medium'
              : 'border-border bg-surface text-foreground hover:border-brand'
          )}
        >
          {val.label}
        </button>
      ))}
    </div>
  </div>
)}
```

---

### 5.4 — Passar contexto de modelagem nas chamadas de geração

**Status:** ⬜

Atualizar `handleGenerateDayIdeas` e `handleGenerateDayScripts` em `page.tsx`:

```typescript
const modelingContext = {
  reference_video_id:    selectedOutlierRef[dayNumber] ?? undefined,
  reference_video_title: outlierFavorites.find(f => f.video_id === selectedOutlierRef[dayNumber])?.title,
  hook_style:            selectedHookStyle[dayNumber] ?? undefined,
}
await generatePlanDayIdeas(planId, dayNumber, modelingContext)
await generatePlanDayScripts(planId, dayNumber, modelingContext)
```

---

### 5.5 — Exibição do roteiro estruturado em blocos

**Status:** ⬜

Função utilitária de parse:
```typescript
function parseScriptBlocks(script: string): Record<string, string> {
  const markers = ['[GANCHO]', '[DESENVOLVIMENTO]', '[CONTEÚDO PRINCIPAL]', '[FECHAMENTO]']
  // split por marcadores e retorna mapa { 'GANCHO': '...', 'DESENVOLVIMENTO': '...', ... }
}
```

Renderização com cores por bloco:
```tsx
const BLOCK_CONFIG = {
  'GANCHO':            { color: 'text-orange-500', bg: 'bg-orange-500/10', icon: '🪝' },
  'DESENVOLVIMENTO':   { color: 'text-blue-500',   bg: 'bg-blue-500/10',   icon: '📖' },
  'CONTEÚDO PRINCIPAL':{ color: 'text-green-500',  bg: 'bg-green-500/10',  icon: '🎯' },
  'FECHAMENTO':        { color: 'text-purple-500', bg: 'bg-purple-500/10', icon: '🔔' },
}
```

Badge de referência:
```tsx
{video.reference_video_title && (
  <p className="text-xs text-muted-foreground italic">
    Modelado com base em: <span className="font-medium">{video.reference_video_title}</span>
  </p>
)}
```

Botão "Remodelar com outro Gancho":
```tsx
<Button variant="outline" size="sm" onClick={() => {
  setSelectedHookStyle(prev => { const n = {...prev}; delete n[dayNumber]; return n })
  handleGenerateDayScripts(dayNumber)
}}>
  Remodelar com outro Gancho
</Button>
```

---

### 5.6 — CTR Advisor (pós-roteiro)

**Status:** ⬜

Seção expansível "Estratégia de Clique" que aparece após roteiros gerados:

```tsx
{/* Estado local: titleDraft, ctrResult, isAnalyzingCTR */}
<div className="mt-3 rounded-lg border border-border bg-surface p-3">
  <h4 className="text-sm font-semibold mb-2">🎨 Estratégia de Clique (CTR Advisor)</h4>
  <div className="flex gap-2">
    <input
      value={titleDraft}
      onChange={e => setTitleDraft(e.target.value)}
      placeholder="Cole ou edite o título do vídeo..."
      className="flex-1 rounded-lg border border-border bg-surface px-3 py-2 text-sm ..."
    />
    <Button size="sm" onClick={handleAnalyzeCTR} disabled={isAnalyzingCTR}>
      {isAnalyzingCTR ? <Loader2 className="size-3.5 animate-spin" /> : 'Analisar'}
    </Button>
  </div>

  {ctrResult && (
    <div className="mt-3 space-y-3">
      {/* Gauge 0-100 */}
      <div className="flex items-center gap-3">
        <div className="text-3xl font-bold text-brand">{ctrResult.score}</div>
        <div className="flex-1">
          <div className="h-2 rounded-full bg-muted overflow-hidden">
            <div style={{ width: `${ctrResult.score}%` }} className="h-full bg-brand transition-all" />
          </div>
          <div className="flex justify-between text-xs text-muted-foreground mt-1">
            <span>Clareza: {ctrResult.clarity}/10</span>
            <span>Curiosidade: {ctrResult.curiosity}/10</span>
            <span>Emoção: {ctrResult.emotion}/10</span>
          </div>
        </div>
      </div>

      {/* Título melhorado */}
      <button
        onClick={() => setTitleDraft(ctrResult.improved_title)}
        className="w-full text-left rounded-lg border border-brand/30 bg-brand/5 px-3 py-2 text-sm hover:bg-brand/10 transition-colors"
      >
        💡 <span className="font-medium">{ctrResult.improved_title}</span>
        <span className="text-xs text-muted-foreground ml-2">(clique para usar)</span>
      </button>

      {/* Conceito da thumbnail */}
      <div className="rounded-lg border border-border bg-muted/20 p-3 text-sm space-y-1">
        <p className="font-medium text-xs text-foreground-subtle uppercase tracking-wide">Conceito da Thumbnail</p>
        <p>{ctrResult.thumbnail_concept}</p>
        <p className="mt-1 rounded bg-brand/10 px-2 py-0.5 inline-block text-brand font-bold text-xs">
          TEXTO: {ctrResult.thumbnail_text}
        </p>
      </div>

      {/* Feedback */}
      <p className="text-xs text-muted-foreground">{ctrResult.feedback}</p>
    </div>
  )}
</div>
```

---

## FASE 6 — Testes do Backend

### 6.1 — `tests/test_api_llm_modeling.py` (novo)

**Status:** ⬜

**Arquivo a criar:** `apps/api/tests/test_api_llm_modeling.py`

```python
"""Testes dos endpoints de modelagem de conteúdo: generate-script com referência,
generate-titles com referência e ctr-advisor."""
import uuid
import pytest
from unittest.mock import Mock, patch, MagicMock
from fastapi.testclient import TestClient
from app.main import app
from app.core.auth import get_current_user
from app.core.database import get_db
from app.models.user import User, UserRole


@pytest.fixture
def client():
    mock_user = User(id=uuid.uuid4(), email="test@example.com", role=UserRole.USER)
    mock_db = Mock()
    app.dependency_overrides[get_current_user] = lambda: mock_user
    app.dependency_overrides[get_db] = lambda: mock_db
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def mock_llm_service():
    with patch("app.api.llm.get_llm_service") as mock:
        service = MagicMock()
        mock.return_value = service
        yield service


class TestGenerateScriptWithModeling:
    def test_generate_script_without_reference_uses_generic_prompt(self, client, mock_llm_service):
        mock_llm_service.generate_content.return_value = {
            "content": "HOOK: gancho\nROTEIRO: roteiro",
            "tokens_used": 100,
            "cost_usd": "0.001",
        }
        response = client.post("/api/llm/generate-script", json={
            "niche": "finanças", "subniche": "investimentos",
        })
        assert response.status_code == 200
        call_kwargs = mock_llm_service.generate_content.call_args
        assert "MODELAGEM" not in call_kwargs.kwargs.get("prompt", "")

    def test_generate_script_with_reference_injects_modeling_context(self, client, mock_llm_service):
        mock_llm_service.generate_content.return_value = {
            "content": "[GANCHO]\nconteúdo\n[DESENVOLVIMENTO]\ndev\n[CONTEÚDO PRINCIPAL]\ncp\n[FECHAMENTO]\nfim",
            "tokens_used": 200,
            "cost_usd": "0.002",
        }
        response = client.post("/api/llm/generate-script", json={
            "niche": "finanças",
            "subniche": "investimentos",
            "reference_video_title": "Como perdi R$50k e aprendi a investir",
            "hook_style": "negativo",
        })
        assert response.status_code == 200
        call_kwargs = mock_llm_service.generate_content.call_args
        prompt = call_kwargs.kwargs.get("prompt", "")
        assert "Como perdi R$50k" in prompt
        assert "MODELAGEM" in prompt
        assert "negativo" in prompt.lower() or "pare de" in prompt.lower()

    def test_generate_script_invalid_hook_style_returns_422(self, client, mock_llm_service):
        response = client.post("/api/llm/generate-script", json={
            "niche": "finanças", "subniche": "investimentos",
            "hook_style": "invalido",
        })
        assert response.status_code == 422

    def test_generate_script_with_all_hook_styles(self, client, mock_llm_service):
        mock_llm_service.generate_content.return_value = {
            "content": "[GANCHO]\nok\n[DESENVOLVIMENTO]\nok\n[CONTEÚDO PRINCIPAL]\nok\n[FECHAMENTO]\nok",
            "tokens_used": 100, "cost_usd": "0.001",
        }
        valid_styles = ["negativo", "descoberta", "contra_intuitivo", "beneficio", "pergunta"]
        for style in valid_styles:
            resp = client.post("/api/llm/generate-script", json={
                "niche": "n", "subniche": "s",
                "reference_video_title": "Título Ref",
                "hook_style": style,
            })
            assert resp.status_code == 200, f"Falhou para hook_style={style}"


class TestGenerateTitlesWithModeling:
    def test_generate_titles_with_reference_uses_modeling_prompt(self, client, mock_llm_service):
        mock_llm_service.generate_content.return_value = {
            "content": "1. Título A\n2. Título B\n3. Título C",
            "tokens_used": 50, "cost_usd": "0.0005",
        }
        response = client.post("/api/llm/generate-titles", json={
            "topic": "investimentos", "niche": "finanças",
            "reference_video_title": "Como perdi R$50k e aprendi a investir",
        })
        assert response.status_code == 200
        prompt = mock_llm_service.generate_content.call_args.kwargs.get("prompt", "")
        assert "Como perdi R$50k" in prompt
        assert "MODELAGEM" in prompt


class TestCTRAdvisor:
    def test_ctr_advisor_returns_valid_response(self, client, mock_llm_service):
        mock_llm_service.generate_content.return_value = {
            "content": '{"score": 78, "clarity": 8, "curiosity": 7, "emotion": 6,'
                       '"improved_title": "Como NUNCA Mais Perder Dinheiro em Ações",'
                       '"thumbnail_concept": "Gráfico caindo com seta vermelha",'
                       '"thumbnail_text": "ERRO FATAL",'
                       '"feedback": "Título forte, mas pode ser mais específico."}',
            "tokens_used": 150, "cost_usd": "0.0015",
        }
        response = client.post("/api/llm/ctr-advisor", json={
            "title": "Como perder menos dinheiro na bolsa",
            "niche": "finanças",
        })
        assert response.status_code == 200
        data = response.json()
        assert 0 <= data["score"] <= 100
        assert 0 <= data["clarity"] <= 10
        assert 0 <= data["curiosity"] <= 10
        assert 0 <= data["emotion"] <= 10
        assert len(data["improved_title"]) > 0
        assert len(data["thumbnail_text"].split()) <= 3
        assert len(data["feedback"]) > 0

    def test_ctr_advisor_handles_malformed_json_from_llm(self, client, mock_llm_service):
        mock_llm_service.generate_content.return_value = {
            "content": "```json\n{\"score\": 60, \"clarity\": 6, \"curiosity\": 5, \"emotion\": 5,"
                       "\"improved_title\": \"Título Melhorado\","
                       "\"thumbnail_concept\": \"Conceito\","
                       "\"thumbnail_text\": \"TEXTO THUMB\","
                       "\"feedback\": \"Feedback aqui.\"}\n```",
            "tokens_used": 100, "cost_usd": "0.001",
        }
        response = client.post("/api/llm/ctr-advisor", json={
            "title": "Título qualquer", "niche": "finanças",
        })
        assert response.status_code == 200

    def test_ctr_advisor_requires_title_and_niche(self, client, mock_llm_service):
        response = client.post("/api/llm/ctr-advisor", json={"title": "Título"})
        assert response.status_code == 422

    def test_ctr_advisor_title_too_short_returns_422(self, client, mock_llm_service):
        response = client.post("/api/llm/ctr-advisor", json={"title": "ab", "niche": "finanças"})
        assert response.status_code == 422


class TestGenerateDayIdeasWithModeling:
    def test_generate_day_ideas_with_reference_passes_to_llm(self, client, mock_llm_service):
        """Garante que reference_video_title chega ao prompt de ideias."""
        mock_llm_service.generate_content.return_value = {
            "content": '{"ideas": [{"title": "Ideia 1", "description": "Desc 1"},'
                       '{"title": "Ideia 2", "description": "Desc 2"},'
                       '{"title": "Ideia 3", "description": "Desc 3"}]}',
            "tokens_used": 200, "cost_usd": "0.002",
        }
        # Mockar o banco para retornar um plano válido com niche/subniche
        # (detalhes dependem da implementação final do endpoint)
        ...
```

---

### 6.2 — `tests/test_use_case_generate_modeled_script.py` (novo)

**Status:** ⬜

**Arquivo a criar:** `apps/api/tests/test_use_case_generate_modeled_script.py`

```python
"""Testes unitários do GenerateModeledScriptUseCase."""
import uuid
import pytest
from unittest.mock import Mock, patch, MagicMock
from app.starter.application.use_cases.generate_modeled_script import GenerateModeledScriptUseCase


class TestGenerateModeledScriptUseCase:
    @pytest.fixture
    def db(self):
        return Mock()

    @pytest.fixture
    def use_case(self, db):
        return GenerateModeledScriptUseCase(db)

    def test_execute_without_reference_builds_generic_prompt(self, use_case):
        with patch("app.starter.application.use_cases.generate_modeled_script.get_llm_service") as mock_svc:
            service = MagicMock()
            service.generate_content.return_value = {
                "content": "[GANCHO]\nok\n[DESENVOLVIMENTO]\nok\n[CONTEÚDO PRINCIPAL]\nok\n[FECHAMENTO]\nok",
                "tokens_used": 100, "cost_usd": "0.001",
            }
            mock_svc.return_value = service
            result = use_case.execute(
                user_id=str(uuid.uuid4()),
                niche="finanças", subniche="investimentos",
                topic="Como investir em ações",
            )
            assert "script" in result
            call_prompt = service.generate_content.call_args.kwargs["prompt"]
            assert "MODELAGEM" not in call_prompt

    def test_execute_with_reference_injects_reference_title(self, use_case):
        with patch("app.starter.application.use_cases.generate_modeled_script.get_llm_service") as mock_svc:
            service = MagicMock()
            service.generate_content.return_value = {
                "content": "[GANCHO]\nok\n[DESENVOLVIMENTO]\nok\n[CONTEÚDO PRINCIPAL]\nok\n[FECHAMENTO]\nok",
                "tokens_used": 100, "cost_usd": "0.001",
            }
            mock_svc.return_value = service
            result = use_case.execute(
                user_id=str(uuid.uuid4()),
                niche="finanças", subniche="investimentos",
                topic="Como investir em ações",
                reference_video_title="Como perdi R$50k na bolsa",
                hook_style="negativo",
            )
            call_prompt = service.generate_content.call_args.kwargs["prompt"]
            assert "Como perdi R$50k na bolsa" in call_prompt
            assert "MODELAGEM" in call_prompt

    def test_execute_returns_script_with_all_four_blocks(self, use_case):
        with patch("app.starter.application.use_cases.generate_modeled_script.get_llm_service") as mock_svc:
            service = MagicMock()
            service.generate_content.return_value = {
                "content": "[GANCHO]\nGancho aqui.\n[DESENVOLVIMENTO]\nDev aqui.\n[CONTEÚDO PRINCIPAL]\nCP.\n[FECHAMENTO]\nFim.",
                "tokens_used": 100, "cost_usd": "0.001",
            }
            mock_svc.return_value = service
            result = use_case.execute(
                user_id=str(uuid.uuid4()),
                niche="finanças", subniche="investimentos",
                topic="Investimentos",
                reference_video_title="Título ref",
                hook_style="descoberta",
            )
            assert "[GANCHO]" in result["script"]
            assert "[DESENVOLVIMENTO]" in result["script"]
            assert "[CONTEÚDO PRINCIPAL]" in result["script"]
            assert "[FECHAMENTO]" in result["script"]

    def test_execute_with_unknown_hook_style_falls_back_gracefully(self, use_case):
        with patch("app.starter.application.use_cases.generate_modeled_script.get_llm_service") as mock_svc:
            service = MagicMock()
            service.generate_content.return_value = {"content": "roteiro", "tokens_used": 50, "cost_usd": "0.0"}
            mock_svc.return_value = service
            result = use_case.execute(
                user_id=str(uuid.uuid4()),
                niche="n", subniche="s", topic="t",
                reference_video_title="Ref",
                hook_style="estilo_invalido",
            )
            assert "script" in result
```

---

## FASE 7 — Testes do Frontend

### 7.1 — `__tests__/lib/api/starter-modeling.test.ts` (novo)

**Status:** ⬜

**Arquivo a criar:** `apps/web/__tests__/lib/api/starter-modeling.test.ts`

```typescript
/**
 * Testes para as novas funções de modelagem de conteúdo em starter.ts:
 * analyzeCTR, HOOK_LABELS, HookStyle
 */
import { analyzeCTR, HOOK_LABELS } from '@/lib/api/starter'

global.fetch = jest.fn()

const mockToken = 'mock-token'
jest.mock('@/lib/api/auth', () => ({
  getStoredToken: () => mockToken,
}))

describe('analyzeCTR', () => {
  beforeEach(() => { jest.clearAllMocks() })

  it('calls /api/llm/ctr-advisor with correct body', async () => {
    ;(fetch as jest.Mock).mockResolvedValueOnce({
      ok: true,
      json: async () => ({
        score: 75, clarity: 7, curiosity: 8, emotion: 6,
        improved_title: 'Título Melhorado',
        thumbnail_concept: 'Conceito visual',
        thumbnail_text: 'NUNCA FAÇA',
        feedback: 'Bom título.',
      }),
    })
    const result = await analyzeCTR({ title: 'Título Teste', niche: 'finanças' })
    expect(fetch).toHaveBeenCalledWith(
      expect.stringContaining('/api/llm/ctr-advisor'),
      expect.objectContaining({
        method: 'POST',
        headers: expect.objectContaining({ Authorization: `Bearer ${mockToken}` }),
        body: JSON.stringify({ title: 'Título Teste', niche: 'finanças' }),
      })
    )
    expect(result.score).toBe(75)
    expect(result.thumbnail_text).toBe('NUNCA FAÇA')
  })

  it('throws when API returns non-ok status', async () => {
    ;(fetch as jest.Mock).mockResolvedValueOnce({ ok: false, status: 400 })
    await expect(analyzeCTR({ title: 'T', niche: 'n' })).rejects.toThrow()
  })
})

describe('HOOK_LABELS', () => {
  it('has all 5 hook styles', () => {
    const expectedKeys = ['negativo', 'descoberta', 'contra_intuitivo', 'beneficio', 'pergunta']
    expect(Object.keys(HOOK_LABELS)).toEqual(expect.arrayContaining(expectedKeys))
  })

  it('each hook has label, template and description', () => {
    Object.values(HOOK_LABELS).forEach(hook => {
      expect(hook.label).toBeTruthy()
      expect(hook.template).toBeTruthy()
      expect(hook.description).toBeTruthy()
    })
  })
})
```

---

### 7.2 — `__tests__/components/dashboard/my-launch-modeling.test.tsx` (novo)

**Status:** ⬜

**Arquivo a criar:** `apps/web/__tests__/components/dashboard/my-launch-modeling.test.tsx`

```typescript
/**
 * Testes da UI de Modelagem de Conteúdo nos dias 9-18 do My Launch.
 * Cobre: seleção de Outlier de referência, seleção de gancho,
 * geração com contexto de modelagem, exibição de blocos e CTR Advisor.
 */
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import * as starterApi from '@/lib/api/starter'

jest.mock('@/lib/api/starter')
jest.mock('@/lib/contexts/locale-context', () => ({
  useLocale: jest.fn(() => ({ locale: 'pt-BR', setLocale: jest.fn() })),
}))
jest.mock('next/navigation', () => ({ useSearchParams: () => new URLSearchParams() }))

const mockFavorites: starterApi.OutlierFavoriteItem[] = [
  {
    video_id: 'vid001',
    title: 'Como perdi R$50k na bolsa',
    thumbnail_url: 'https://i.ytimg.com/vi/vid001/hqdefault.jpg',
    channel_title: 'Canal Finanças',
    view_count_text: '1.2M views',
    published_time_text: '6 meses atrás',
  },
]

const mockCTRResult: starterApi.CTRAdvisorResponse = {
  score: 82,
  clarity: 8,
  curiosity: 9,
  emotion: 7,
  improved_title: 'Como NUNCA Mais Perder Dinheiro em Ações',
  thumbnail_concept: 'Gráfico vermelho caindo com rosto chocado',
  thumbnail_text: 'ERRO FATAL',
  feedback: 'Título com forte apelo emocional e boa curiosidade.',
}

describe('Modeling UI — Outlier Reference Selector', () => {
  beforeEach(() => {
    jest.clearAllMocks()
    ;(starterApi.getOutlierFavorites as jest.Mock).mockResolvedValue({ videos: mockFavorites })
  })

  it('shows outlier chips when favorites exist', async () => {
    // render do componente/página relevante ...
    await waitFor(() => {
      expect(screen.getByText('Como perdi R$50k na bolsa')).toBeInTheDocument()
    })
  })

  it('shows message when no favorites exist', async () => {
    ;(starterApi.getOutlierFavorites as jest.Mock).mockResolvedValue({ videos: [] })
    // render ...
    await waitFor(() => {
      expect(screen.getByText(/Favorite vídeos Outliers/i)).toBeInTheDocument()
    })
  })

  it('highlights selected outlier chip', async () => {
    // render, clicar no chip, verificar classe brand
  })
})

describe('Modeling UI — Hook Style Selector', () => {
  it('shows hook selector after outlier is selected', async () => {
    // selecionar outlier → verificar que os 5 ganchos aparecem
    const hookLabels = ['Resultado Negativo', 'Descoberta Acidental', 'Contra-Intuitivo', 'Benefício Imediato', 'Pergunta Provocativa']
    hookLabels.forEach(label => {
      expect(screen.getByText(label)).toBeInTheDocument()
    })
  })
})

describe('Modeling UI — Script Blocks', () => {
  it('renders script in 4 colored blocks when markers are present', () => {
    const scriptWithBlocks = '[GANCHO]\nTeste gancho\n[DESENVOLVIMENTO]\nDev\n[CONTEÚDO PRINCIPAL]\nCP\n[FECHAMENTO]\nFim'
    // renderizar o componente de exibição do script com scriptWithBlocks
    expect(screen.getByText('🪝')).toBeInTheDocument()    // ícone do GANCHO
    expect(screen.getByText('🎯')).toBeInTheDocument()    // ícone do CONTEÚDO PRINCIPAL
    expect(screen.getByText('🔔')).toBeInTheDocument()    // ícone do FECHAMENTO
  })

  it('shows reference video badge when script was modeled', () => {
    // renderizar com reference_video_title = 'Como perdi R$50k na bolsa'
    expect(screen.getByText(/Modelado com base em:/i)).toBeInTheDocument()
    expect(screen.getByText('Como perdi R$50k na bolsa')).toBeInTheDocument()
  })
})

describe('CTR Advisor', () => {
  beforeEach(() => {
    ;(starterApi.analyzeCTR as jest.Mock).mockResolvedValue(mockCTRResult)
  })

  it('shows score and breakdown after analysis', async () => {
    // render, digitar título, clicar Analisar
    await waitFor(() => {
      expect(screen.getByText('82')).toBeInTheDocument()
      expect(screen.getByText(/Clareza: 8/i)).toBeInTheDocument()
      expect(screen.getByText('ERRO FATAL')).toBeInTheDocument()
    })
  })

  it('fills title input when clicking improved_title', async () => {
    // verificar que clicar no título melhorado atualiza o input
  })

  it('shows loading state while analyzing', async () => {
    ;(starterApi.analyzeCTR as jest.Mock).mockImplementation(
      () => new Promise(resolve => setTimeout(() => resolve(mockCTRResult), 100))
    )
    // verificar spinner
  })
})
```

---

## Checklist geral de implementação

| # | Fase | Item | Arquivo(s) | Status |
|---|---|---|---|---|
| 1 | 1.1 | Campos `reference_video_title`, `reference_video_id`, `hook_style` em `ScriptGenerationRequest` | `api/llm.py` | ✅ |
| 2 | 1.1 | Campos `reference_video_title`, `hook_style` em `TitleGenerationRequest` | `api/llm.py` | ✅ |
| 3 | 1.1 | Constante `HOOK_TEMPLATES` | `api/llm.py` | ✅ |
| 4 | 1.2 | Schemas `CTRAdvisorRequest` / `CTRAdvisorResponse` | `api/llm.py` | ✅ |
| 5 | 2.1 | Prompt de modelagem em `generate_video_script` | `api/llm.py` | ✅ |
| 6 | 2.2 | Prompt de modelagem em `generate_video_titles` | `api/llm.py` | ✅ |
| 7 | 2.3 | Endpoint `POST /api/llm/ctr-advisor` | `api/llm.py` | ✅ |
| 8 | 3.1 | Schema `GenerateDayModelingContext` + passar contexto nas ideias | `api/starter.py` | ✅ |
| 9 | 3.2 | Schema `GenerateDayModelingContext` + passar contexto nos roteiros | `api/starter.py` | ✅ |
| 10 | 3.3 | Use case `GenerateModeledScriptUseCase` | `starter/application/use_cases/generate_modeled_script.py` | ✅ |
| 11 | 4.1 | Interfaces `HookStyle`, `CTRAdvisorRequest/Response`, `GenerateDayModelingContext` | `web/lib/api/starter.ts` | ✅ |
| 12 | 4.2 | Constante `HOOK_LABELS` e utilitários | `web/lib/hook-templates.ts` | ✅ |
| 13 | 4.2 | Função `analyzeCTR()` | `web/lib/api/starter.ts` | ✅ |
| 14 | 4.2 | Atualizar `generatePlanDayIdeas` / `generatePlanDayScripts` para aceitar contexto | `web/lib/api/starter.ts` | ✅ |
| 15 | 5.1 | Estados de modelagem por dia + `useEffect` de carga | `web/app/dashboard/my-launch/page.tsx` | ✅ |
| 16 | 5.2 | Seletor de vídeo de referência (chips com thumbnail) | `web/app/dashboard/my-launch/page.tsx` | ✅ |
| 17 | 5.3 | Seletor de estilo de gancho (5 chips) | `web/app/dashboard/my-launch/page.tsx` | ✅ |
| 18 | 5.4 | Passar contexto nas chamadas de geração | `web/app/dashboard/my-launch/page.tsx` | ✅ |
| 19 | 5.5 | Exibição de roteiro em blocos coloridos + badge de referência | `web/app/dashboard/my-launch/page.tsx` | ✅ |
| 20 | 5.5 | Botão "Remodelar com outro Gancho" | `web/app/dashboard/my-launch/page.tsx` | ✅ |
| 21 | 5.6 | CTR Advisor: input, score gauge, thumbnail concept | `web/app/dashboard/my-launch/page.tsx` | ✅ |
| 22 | 6.1 | Testes backend: `test_api_llm_modeling.py` | `api/tests/` | ✅ |
| 23 | 6.2 | Testes backend: `test_use_case_generate_modeled_script.py` | `api/tests/` | ✅ |
| 24 | 7.1 | Testes frontend: `starter-modeling.test.ts` | `web/__tests__/lib/api/` | ✅ |
| 25 | 7.2 | Testes frontend: `my-launch-modeling.test.tsx` | `web/__tests__/components/dashboard/` | ✅ |

---

## Notas técnicas

### Padrão de use case (seguir obrigatoriamente)
```python
# apps/api/app/starter/application/use_cases/generate_modeled_script.py
"""Use case: gera roteiro modelado a partir de um vídeo Outlier de referência."""
from sqlalchemy.orm import Session
from typing import Optional

class GenerateModeledScriptUseCase:
    """Docstring descritiva do propósito."""

    def __init__(self, db: Session):
        self._db = db

    def execute(self, ...) -> dict:
        """Docstring do método."""
        # Helpers com prefixo _
        ...

    def _build_modeling_prompt(self, ...) -> str:
        ...
```

### Padrão de teste backend (seguir obrigatoriamente)
- `Mock()` para `db` + `dependency_overrides` para `get_current_user` e `get_db`
- `patch("app.api.llm.get_llm_service")` para mockar LLM
- Classes de teste agrupadas por endpoint/use case
- Testar: sucesso, campos inválidos (422), ausência de auth (401), LLM mockado

### Padrão de teste frontend (seguir obrigatoriamente)
- `jest.mock('@/lib/api/starter')` no nível de módulo
- Mock data tipada como constante no topo do arquivo
- `beforeEach(() => jest.clearAllMocks())`
- `describe` por feature, `it` descritivo
- `waitFor` para efeitos assíncronos

### Persistência de estado de seleção
- `outlierRefs_{launchId}` → `Record<number, string>` (dayNumber → videoId)
- `hookStyles_{launchId}` → `Record<number, HookStyle>` (dayNumber → hook style)
- Mesmo padrão de `channelName_{launchId}` já existente

### Marcadores de bloco (imutáveis — usados em parser frontend E prompt backend)
```
[GANCHO]
[DESENVOLVIMENTO]
[CONTEÚDO PRINCIPAL]
[FECHAMENTO]
```
