# RunPod — refinaria de roteiro (Qwen 3 + IBM Granite)

Este documento descreve a integração **antes** e **depois** da camada de texto RunPod no TubeQuant, alinhada a **DDD** e ao padrão **Adapter** já usado em áudio (`IAudioProvider` + infraestrutura).

## Antes

- O motor de texto dos casos de uso (ex.: Expert Outlier) passava apenas por **BYOK** clássico: OpenAI, Gemini, Groq, Anthropic (`HybridLLMService` + `LLMGateway`).
- Cada chamada era essencialmente **stateless** no HTTP, mas o modelo vinha de APIs de chat com políticas próprias; **não havia** segunda passagem barata dedicada a “corte” de vocabulário fora do nicho.
- RunPod no repositório existia sobretudo para **vídeo** (`RunPodClient`, webhooks, `video_runpod_integration_service`).

## Depois

- Novo módulo **`app/llm/`** (hexagonal / DDD enxuto):
  - **`domain/`**: tipos e erros (`NicheDNA`, `RunPodRefineryError`).
  - **`application/`**: `niche_dna_service` — carrega `app/config/niche_dna_shield.json`, extrai o descritor de nicho do `system_instruction` (ex.: blocos “NICHE LOCK” do Expert) e resolve o perfil DNA.
  - **`infrastructure/`**: `RunPodServerlessJobClient` (HTTP `/runsync` ou `/run` + `/status`) e **`RunPodDualPassScriptAdapter`** (Qwen → Granite opcional + **seed aleatório** e **top_p** configuráveis).
- **`HybridLLMService`** ganhou o provedor **`runpod`**: uma linha em `user_llm_configs` com `provider_id=runpod`, `api_key` = **Bearer RunPod**, `model_name` = `runpod-qwen3-granite-dual` (nome lógico para a UI/teste de conexão).
- **Prefixo de injeção** no prompt enviado ao Qwen:  
  `[STRICT MODE: NO CROSS-CONTEXT METAPHORS. USE ONLY {niche} TERMINOLOGY]`  
  concatenado ao `system_instruction` e ao prompt do utilizador (pedido explícito do produto).
- **Sanitização**: o Granite recebe mensagens `system` + `user` com o roteiro bruto; temperatura baixa (padrão **0.1**). Se, após o Granite, ainda existirem ocorrências da lista `forbidden` do DNA, o adapter pode **regerar o Qwen uma vez** com temperatura **0.2** (limite configurável no código do adapter).

## Variáveis de ambiente

Ver `apps/api/.env.example` (secção “RunPod — texto / LLM”). Principais:

| Variável | Função |
|----------|--------|
| `RUNPOD_SCRIPT_QWEN_ENDPOINT_ID` | ID do endpoint Serverless do Qwen (ex.: `qwen3-32b-awq`). |
| `RUNPOD_SCRIPT_GRANITE_ENDPOINT_ID` | ID do endpoint do Granite (ex.: `granite-4-0-h-small`). |
| `RUNPOD_SCRIPT_DUAL_PASS` | `true` = Qwen + Granite; `false` = só Qwen. |
| `RUNPOD_SCRIPT_USE_RUNSYNC` | `true` = POST `…/runsync?wait=…` (simples); `false` = `/run` + polling `/status`. |
| `RUNPOD_SCRIPT_RUNSYNC_WAIT_MS` | Espera máxima do `runsync` (1000–300000 ms, ver docs RunPod). |
| `RUNPOD_SCRIPT_HTTP_TIMEOUT_SECONDS` | Timeout do cliente HTTP. |
| `RUNPOD_SCRIPT_QWEN_TOP_P` / `RUNPOD_SCRIPT_GRANITE_*` | Núcleo de amostragem e rigidez do revisor. |

`RUNPOD_SERVERLESS_API_BASE_URL` continua a ser a base v2 (padrão `https://api.runpod.ai/v2`), partilhada com vídeo quando aplicável.

## BYOK `custom_settings` (opcional)

Sobrescrevem defaults por utilizador (JSON na config LLM):

- `runpod_qwen_endpoint_id`, `runpod_granite_endpoint_id`
- `runpod_dual_pass`, `runpod_use_runsync`, `runpod_qwen_temperature`, `runpod_qwen_top_p`
- `niche_dna_key` ou `runpod_niche_dna_key` — chave do JSON (`FINANCAS_ESTOICO`, `TECH_OUTLIER`, …)

## DNA de nicho

Ficheiro: `apps/api/app/config/niche_dna_shield.json`.  
Cada entrada define `name`, `style`, `allowed_terms`, `forbidden` (termos a cortar ou reescrever na fase Granite).

## Referências RunPod

- [Send API requests](https://docs.runpod.io/serverless/endpoints/send-requests) — `/runsync` vs `/run` + `/status`.
- [Operation reference](https://docs.runpod.io/serverless/endpoints/operation-reference) — parâmetro `wait` e limites.

## Fluxo resumido

```mermaid
flowchart LR
  subgraph usecase [Use Case]
    GW[LLMGateway.ask]
  end
  subgraph hybrid [HybridLLMService]
    RP[_generate_runpod_content]
  end
  subgraph adapter [Infrastructure]
    AD[RunPodDualPassScriptAdapter]
    CL[RunPodServerlessJobClient]
  end
  GW --> hybrid
  RP --> AD
  AD --> CL
  CL --> QW[RunPod Qwen endpoint]
  AD --> GR[RunPod Granite endpoint]
```

## Notas

- Custo/token RunPod depende do endpoint no console; o BYOK devolve `cost_usd` aproximado como `0.00` até haver parsing de `usage` dos workers.
- A extração do nicho a partir do `system_instruction` é **heurística**; para controlo total, defina `niche_dna_key` em `custom_settings`.
- **Testar conexão** (`POST /api/llm/test-connection`): usa `request_type=connection_test` e o backend **desliga o dual pass** (só chama o endpoint Qwen). O Granite instruct costumava falhar ou devolver corpo vazio com o prompt mínimo de teste; a geração real de roteiro continua a usar Qwen+Granite quando `RUNPOD_SCRIPT_DUAL_PASS=true`.
- **Códigos HTTP:** sucesso → **200**; falha de BYOK/upstream (ex. RunPod, quota) → **502** com JSON `success: false`; pedido inválido → **400**; erro interno → **500**. O corpo inclui **`original_error`** e, no RunPod, um trecho do JSON bruto se o texto não for encontrado no formato esperado.
