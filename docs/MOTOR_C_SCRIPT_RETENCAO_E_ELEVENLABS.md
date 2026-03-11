# Motor C: Roteiro com Retenção e Texto para Narração

Documentação do **Motor C** (Gerador de Roteiros) com persona de **Copywriter de Retenção**, níveis de retenção e saída pronta para **ElevenLabs/Play.ht**.

---

## Contexto

O gerador de roteiros deixou de se comportar como “assistente educativo” e passou a seguir as técnicas de **The Game** para vídeos Dark/Tech de alta retenção:

- **Problema:** a IA gerava roteiros “certinhos”, com ganchos longos (“Neste vídeo vou mostrar…”), punchlines genéricas e pouco foco na dor do espectador.
- **Solução:** System Prompt de **Copywriter de Retenção** + parâmetro **retention_level** (default / hardcore) + saída **narration_ready_text** (texto limpo para TTS).

---

## O que foi implementado

### 1. Persona: Copywriter de Retenção

**Arquivo:** `apps/api/app/api/llm.py`

- **`RETENTION_COPYWRITER_RULES`** — regras fixas no prompt:
  - **Hook (0–15s):** proibido “Olá”, “Neste vídeo”, “Hoje vou mostrar”. Começar na **dor** ou no **benefício catastrófico**. Usar **Open Loop** (prometer algo revelado só no final).
  - **Punchlines:** Pattern Interrupts, sem frases motivacionais. Ex.: *“Se você fizer como todo mundo, seu código vai quebrar na sexta à noite.”*
  - **Linguagem:** tom “Conversational & Sharp” (conversa de bar com autoridade).
  - **Estrutura:** (1) Problema real → (2) Solução (Bridge) → (3) Execução objetiva.
  - **Menos “o que é”, mais “como faz”:** cortar definições de dicionário; ir direto para a dor e a solução.

- **`RETENTION_HARDCORE_EXTRA`** — quando `retention_level === "hardcore"`:
  - Gancho em no máximo 2 frases (impacto em ~5s).
  - “Insider Secrets” em vez de punchlines teóricas (ex.: *“O que ninguém te conta sobre o custo do New Relic…”*).
  - Zero introdução; começar com catástrofe ou pergunta que prende.

### 2. Estrutura obrigatória do roteiro (4 blocos)

O prompt exige estes marcadores para separar gancho, desenvolvimento, conteúdo e CTA:

| Bloco                | Uso                                                                 |
|----------------------|---------------------------------------------------------------------|
| `[GANCHO]`           | Primeiros 15–45s. Soco no estômago: dor ou promessa. Sem “Neste vídeo” ou “Olá”. |
| `[DESENVOLVIMENTO]`  | Contexto e credibilidade (~60s). Onde o espectador sofre hoje?      |
| `[CONTEÚDO PRINCIPAL]` | 3 pontos; uma quebra de padrão ou punchline a cada ~30s.           |
| `[FECHAMENTO]`       | CTA que cria loop para o próximo vídeo.                            |

Parágrafos curtos (máx. 2 frases) para o narrador não perder o fôlego.

### 3. Parâmetro `retention_level`

- **Request (backend):** `ScriptGenerationRequest.retention_level`: `"default"` | `"hardcore"`.
- **Default:** Copywriter de Retenção (gancho forte, sem enrolação, punchlines como quebra de padrão).
- **Hardcore:** gancho ultra-curto (2 frases, ~5s), zero enrolação, foco em “Insider Secrets”.

### 4. Função `get_clean_narration_text(script)`

**Arquivo:** `apps/api/app/api/llm.py`

Gera o texto **pronto para colar no ElevenLabs/Play.ht** (apenas o que deve ser lido):

- Remove marcadores de bloco: `[GANCHO]`, `[DESENVOLVIMENTO]`, `[CONTEÚDO PRINCIPAL]`, `[FECHAMENTO]`, `[RETAINER]`, `[CONTENT]`, `[CTA]`, `HOOK:`, `ROTEIRO:`.
- Remove anotações: `(Punchline N)`, `(Gancho)`.
- Colapsa múltiplas quebras de linha (parágrafos curtos).
- Remove linhas que sobram só com números ou parênteses.

**Exemplo:**

- **Entrada (formatted_script):**  
  `[GANCHO]\n(Punchline 1): Sua aplicação vai cair. A pergunta não é "se", é "quando"...`
- **Saída (narration_ready_text):**  
  `Sua aplicação vai cair. A pergunta não é "se", é "quando"...`

### 5. Resposta do endpoint `/api/llm/generate-script`

| Campo                 | Descrição                                                                 |
|-----------------------|---------------------------------------------------------------------------|
| `script`              | Roteiro completo (com marcadores). Equivalente a `formatted_script`.     |
| `formatted_script`    | Idem: roteiro com blocos para leitura/edição.                            |
| `narration_ready_text`| Texto limpo para copiar e colar no ElevenLabs/Play.ht.                  |
| `metadata`            | Inclui `retention_level`, `hook_style`, `niche`, `subniche`, etc.        |

---

## API

### POST `/api/llm/generate-script`

**Body (exemplo):**

```json
{
  "niche": "Tecnologia",
  "subniche": "DevOps",
  "duration_minutes": 10,
  "style": "educational",
  "language": "pt-br",
  "topic": "OpenTelemetry em produção",
  "reference_video_title": "Como monitorar sua aplicação em 5 minutos",
  "hook_style": "beneficio",
  "retention_level": "hardcore"
}
```

**Resposta (exemplo):**

```json
{
  "script": "[GANCHO]\nSua aplicação vai cair...\n\n[DESENVOLVIMENTO]...",
  "formatted_script": "[GANCHO]\nSua aplicação vai cair...",
  "narration_ready_text": "Sua aplicação vai cair. A pergunta não é \"se\", é \"quando\"...",
  "metadata": {
    "niche": "Tecnologia",
    "subniche": "DevOps",
    "retention_level": "hardcore",
    "hook_style": "beneficio",
    "provider": "gemini",
    "model": "gemini-2.0-flash",
    "tokens_used": 1200,
    "cost_usd": "0.002"
  }
}
```

---

## Frontend (Gerador de Roteiro)

**Arquivos:**

- `apps/web/components/dashboard/llm/script-generator.tsx`
- `apps/web/lib/api/starter.ts` (tipos e `generateVideoScript`)
- `apps/web/locales/pt-BR.json` (e en, es)

**Alterações:**

1. **Request:** envio de `retention_level: 'default' | 'hardcore'` no body.
2. **Tipos:** `ScriptGenerationRequest.retention_level` e `ScriptGenerationResponse.narration_ready_text` / `formatted_script`.
3. **UI:**
   - Select **“Nível de retenção”**: “Padrão (Copywriter de Retenção)” e “Hardcore (gancho ultra-curto, zero enrolação)”.
   - Botão **“Copiar para ElevenLabs”**: copia `narration_ready_text` (ou `script` se ausente) e exibe toast: “Texto para narração copiado! Cole no ElevenLabs ou Play.ht.”
4. **i18n:** chaves `retentionLevel`, `retentionDefault`, `retentionHardcore`, `copyForNarration`, `copiedNarration` em pt-BR, en e es.

---

## Fluxo para o usuário (ElevenLabs)

1. Gerar o roteiro no Gerador de Conteúdo (com ou sem “Hardcore”).
2. Clicar em **“Copiar para ElevenLabs”**.
3. Colar o texto no ElevenLabs (ou Play.ht) e gerar o áudio.
4. A pontuação (reticências, exclamações) já está pensada para pausas e ênfase na narração.

**Dica (ElevenLabs):** modelos como Aria ou Adam; Stability ~30–40%; Clarity + Similarity ~75%.

---

## Uso interno: `generate_script_impl`

A função **`generate_script_impl`** (usada pelo Starter / Meu Lançamento e outros fluxos internos) foi alinhada ao mesmo comportamento:

- Usa **RETENTION_COPYWRITER_RULES** e a mesma estrutura de 4 blocos.
- Retorna **`narration_ready_text`** além de **`script`** e **`formatted_script`**.

Assim, roteiros gerados pelo plano de conteúdo também saem no formato de retenção e com texto pronto para narração.

---

## Resumo

| Item                         | Onde está |
|-----------------------------|-----------|
| Regras Copywriter de Retenção | `llm.py`: `RETENTION_COPYWRITER_RULES`, `RETENTION_HARDCORE_EXTRA` |
| Limpeza para TTS            | `llm.py`: `get_clean_narration_text()` |
| Nível de retenção           | Request: `retention_level`; UI: select no script-generator |
| Texto para ElevenLabs       | Response: `narration_ready_text`; UI: botão “Copiar para ElevenLabs” |

Integração direta com a **API do ElevenLabs** (gerar áudio em 1 clique no dashboard) pode ser documentada e implementada em um doc/fase separados.

---

## Central do Kit Viral (entrega)

O roteiro e o `narration_ready_text` gerados pelo Motor C podem ser enviados para a **Central do Kit Viral** (Mission Control), onde o usuário encontra tudo em uma página única: script, cópia para narração, estratégia de thumbnail e checklist de postagem. Ver **docs/CENTRAL_KIT_VIRAL.md**.

---

## Central do Kit Viral (entrega)

O roteiro e o texto para narração gerados pelo Motor C podem ser levados para a **Central do Kit Viral**, página única de entrega (Mission Control):

- **Rota:** `/dashboard/kit-viral`
- **Como chegar:** no Gerador de Conteúdo, após gerar o script, o botão **"Abrir Central do Kit"** salva o kit no `sessionStorage` e redireciona para essa página.
- Na Central: roteiro formatado, "Copiar texto limpo" (ElevenLabs), estratégia de thumbnail (Motor E / CTR Advisor), checklist de postagem e "Gerar nova variação".

Documentação completa: **[CENTRAL_KIT_VIRAL.md](./CENTRAL_KIT_VIRAL.md)**.
