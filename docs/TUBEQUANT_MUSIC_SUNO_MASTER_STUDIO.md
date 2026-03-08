# TubeQuant Music — Suno Master Studio (Estação de Produção de Prompts Musicais)

Documento de especificação para a ferramenta **independente e matadora** de canais de música (estilo Lofi Girl, Synthwave Retro, Meditative Sleep). Objetivo: criar um **império de canais de música** e desbancar concorrentes que oferecem apenas “gênero + clima”.

**Status do setup (pré-implementação):**
- Motor C (Musical): configurado para prompts de engenharia de som.
- Integração API: pronta para o endpoint Suno (ex.: `/full_gen` via docs.sunoapi.org).
- UX alvo: evoluir de formulário simples para **Studio Virtual / Mesa de Som**.

---

## 0. Padrão Domain do Projeto

O TubeQuant segue **domain-driven layout** em módulos (ex.: `starter/`, `pro/`). O Music deve seguir o mesmo padrão para consistência e testabilidade.

### Estrutura recomendada (backend)

| Camada | Caminho | Responsabilidade |
|--------|---------|------------------|
| **Domain** | `app/music/domain/` | Value objects e regras puras de negócio. Ex.: `style_config.py` (dataclass StyleConfig), `prompt_layers.py` ou `prompt_builder.py` — lógica de camadas (fidelidade, espacialidade, instrumentação) e regras Energia/Nostalgia **sem I/O**, sem Session. |
| **Application (use cases)** | `app/music/application/use_cases/` | Um use case por ação. Ex.: `GenerateAudioPromptUseCase`, `GenerateMusicKitUseCase`. Recebem `db: Session` (e opcionalmente serviços injetados); orquestram domain + `app.services` (LLM, Suno) e repositórios; método `execute(...)` retorna DTO/response. |
| **Infrastructure** | `app/music/infrastructure/` (opcional) | Cliente HTTP para a API Suno (ex.: `suno_client.py`), se quiser isolar chamadas externas. Alternativa: manter chamada Suno dentro de um service em `app.services` usado pelo use case. |
| **Services (shared)** | `app/services/` | Serviços reutilizáveis: `hybrid_llm_service` (Gemini), `image_service` (Nano Banana 2). O use case usa esses serviços; a lógica específica de “montar prompt Suno” pode ficar no **domain** (prompt_builder) e a orquestração (chamar LLM + Suno + montar ZIP) no **use case** ou em um `MusicService` em `app.services` chamado pelo use case (padrão análogo ao `StarterService`). |
| **API** | `app/api/music.py` (router) | Endpoints HTTP. Instanciam use case com `db`: `use_case = GenerateMusicKitUseCase(db)` e chamam `use_case.execute(request, current_user.id)`. Registrar router em `main.py` (ex.: `app.include_router(music.router, prefix="/api/music", tags=["music"])`). |

### Fluxo resumido

1. **API** → valida request, obtém `current_user`, `db` → chama **Use Case**.
2. **Use Case** → usa **Domain** (build prompt layers) + **LLM service** (Gemini para texto criativo/fusão) + **Suno client/service** (full_gen) + **image_service** (capa) → monta resposta e/ou ZIP.
3. **Domain** → apenas funções/classes puras: entrada `StyleConfig` → saída strings de prompt (sem rede, sem DB).

Assim o Music fica alinhado ao padrão já usado em `starter` e `pro` (use cases + domain + API).

---

## 1. Objetivo e Diferencial

| Aspecto | Concorrente | TubeQuant Music |
|--------|-------------|------------------|
| Prompt | Tags simples (Jazz, Soul) | **Engenharia de áudio** (44.1kHz, mastered, instrumentação realista) |
| Volume | 1 música por vez | **Batch mode** (álbum completo, 5–10 faixas) |
| SEO | Não possui | **Títulos e tags automáticas** + descrição viral |
| Visual | Sem imagem | **Capa de álbum integrada** (Nano Banana 2) |
| API | Usuário copia/cola | **Integração direta Suno v4** + áudio na tela |

O diferencial não é “gerar um prompt”; é tratar o **Suno como um sintetizador profissional** — um **Sound Designer de IA**.

---

## 2. Backend: Serviços e Lógica

### 2.1 Serviço principal: `app/services/music_channel_service.py`

Foco: **gerar prompts técnicos para o Suno v4**.

- **Entrada:** “Gênero base” + configuração de estilo.
- **Ação:** aplicar **camadas de mixagem** automaticamente.

**Camadas a injetar no prompt:**

| Camada | Descrição | Exemplo |
|--------|-----------|--------|
| **Fidelidade (Fidelity)** | Qualidade de estúdio | `44.1kHz`, `studio-grade`, `high dynamic range`, `professionally mastered` |
| **Espacialidade (Reverb/Delay)** | Por gênero | Lofi: `vintage tape saturation`, `vinyl crackle`, `wide stereo field` |
| **Instrumentação realista** | Evitar “demo de teclado barato” | Em vez de “Samba”: `authentic 7-string nylon guitar`, `crisp pandeiro`, `deep surdo patterns` |

### 2.2 Serviço de produção: `app/services/music_service.py` (ou extensão do anterior)

**Função central:** `generate_music_for_channel(style_config)`.

1. **Gemini** gera o prompt técnico “The Game” a partir de `style_config`.
2. **Chamada direta à API Suno** (ex.: docs.sunoapi.org):

```python
# Exemplo de integração (endpoint conforme documentação Suno)
response = requests.post(
    "https://api.sunoapi.org/api/v1/full_gen",
    json={
        "prompt": professional_prompt,
        "make_instrumental": style_config.instrumental,
        "model": "v4"
    }
)
return response.json()  # .mp3 + capa gerada pela IA
```

**Regras de ouro do Prompt Builder:**

- Se **Energia > 80%:** adicionar `sidechained compression`, `driving bassline`, `high-energy transients`, `mastered for clubs`.
- Se **Nostalgia > 70%:** adicionar `vintage tube saturation`, `1980s analog hardware`, `warm tape hiss`, `melancholic chord progression`.
- **Sempre injetar:** `high-fidelity`, `44.1kHz`, `professional studio mix`, `wide stereo image`, `no vocals` (se instrumental).

### 2.3 Endpoint unificado: `/generate-music-kit` (ProductionKitExporter)

Unifica o que o Suno oferece via API:

- **Batch generation:** gerar 5 (ou 10) músicas de uma vez para variedade.
- **Metadata package:** arquivo `.txt` com:
  - **Tracklist:** nomes criativos por faixa.
  - **Tags de SEO:** até ~500 palavras-chave relevantes ao gênero.
  - **Description template:** com links de licença e gatilhos de inscrição.
- **Visual match:** chamar **Nano Banana 2** para arte de capa alinhada ao estilo (ex.: Chill → estética lofi/anime).

### 2.4 Mapeamento do retorno Suno para o frontend

No `music_service.py`, garantir que o retorno da API Suno seja mapeado para:

- URLs temporárias de áudio e imagens de capa.
- **Títulos por faixa:** gerar via Gemini (ex.: “Neon Dreams”, “Rainy Night in Tokyo”) para cada música do batch.

### 2.5 Descrição viral: `generate_viral_description`

Função que gera o conteúdo de **YOUTUBE_READY.txt**:

- **Timestamps:** somar a duração de cada faixa (retorno Suno) para tracklist com tempos reais (ex.: `00:00 - Track 1`, `03:15 - Track 2`).
- **Gatilhos de retenção:** frases como “O segredo está na faixa 3” para incentivar uso dos capítulos.
- **SEO:** bloco de tags no final da descrição com termos mais buscados do nicho.

**Template de descrição viral (exemplo):**

```text
🚀 [TÍTULO GERADO]: [NOME DO ÁLBUM] - [ESTILO] Mix 2026

Submerja nesta experiência sonora exclusiva gerada por IA de alta fidelidade.
Perfeito para: #Estudar #Trabalhar #Relaxar

---
🎵 TRACKLIST (Suno v4 Engine):
00:00 - [Track 1 Name]
03:15 - [Track 2 Name]
...

---
✨ SOBRE ESTE ÁLBUM:
Este projeto foi desenvolvido utilizando engenharia sonora de ponta...
Cada faixa foi masterizada em 44.1kHz para máxima clareza.

---
📌 INSCREVA-SE para mais vibrações diárias.
Deixe um comentário dizendo qual faixa foi sua favorita!

#MusicMix #Lofi #SunoAI #StudyBeats #[TAG_EXTRA_IA]
```

---

## 3. Interface de usuário: “Mesa de Som”

A UI do TubeQuant Music deve parecer um **mixer real**, não um formulário estático.

### 3.1 Sliders de emoção (Vibe)

- **Sliders que dosam o “Vibe”:** de 0 a 100 para dimensões como:
  - **Energia do Canal**
  - **Nostalgia / Vibe**
  - (Opcional: Melancolia, etc.)
- Valores alimentam o Prompt Builder no backend (ex.: Energia > 80%, Nostalgia > 70%).

### 3.2 Seletor de época

- **Assinatura sonora:** ex.: “1970s Warm Analog”, “1980s Neon Synth”, “2026 Modern Crisp”.
- Um único controle (botão/select) para escolher a época.

### 3.3 Combinador genético

- Usuário seleciona **dois gêneros** (ex.: Bossa Nova + Trap).
- **Gemini** gera a “fusão perfeita” para o prompt Suno.

### 3.4 Modo de geração (Batch)

- **Single Track:** 1 música.
- **Full Album:** 10 variações consistentes da mesma identidade.
- **YouTube Loop:** 1 hora de música infinita (conforme capacidade da API).

### 3.5 Componente: `MusicStudioMixer` (Suno Master Studio)

- Título: **SUNO MASTER STUDIO**.
- Sliders de Energia e Nostalgia (ou equivalentes).
- Seletor “Modo de Geração” (Single / Full Album / YouTube Loop).
- Botão principal: **GERAR ÁLBUM VIRAL (SUNO v4)**.

Estilo visual sugerido: fundo escuro (slate-900), bordas amarelas/douradas, aparência de “rack de estúdio”.

### 3.6 Componente: `MusicBatchPlayer`

- Lista das faixas geradas (ex.: 5 faixas).
- Por faixa:
  - Botão **Play/Pause**.
  - Nome da faixa, duração, tags (ex.: `duration • tags`).
  - Botão **Download** (hover).
- Rodapé: botão **BAIXAR KIT DE PRODUÇÃO COMPLETO (.ZIP)**.

### 3.7 Gerador de títulos “magnéticos”

- Lógica por estilo:
  - **Chill/Lofi:** `[Nome do Álbum] - Lofi Hip Hop Radio ☕ Beats to Relax/Study to [2026]`
  - **Synthwave:** `Midnight Drive - 80s Retro Synthwave / Cyberpunk Mix`
  - **Meditative:** `Deep Sleep Music - 432Hz Healing Frequency / Stress Relief`

---

## 4. Integração API Suno

- **Referência:** docs.sunoapi.org.
- **Endpoint alvo:** `full_gen` (ex.: `https://api.sunoapi.org/api/v1/full_gen`).
- **Payload:** `prompt`, `make_instrumental`, `model: "v4"` (e demais parâmetros da doc).
- **Resposta:** mapear para URLs de áudio (.mp3) e capa; usar duração e metadados para tracklist e descrição.

---

## 5. Exportação “Ready-to-Post” (Kit completo)

O botão **“Baixar Kit”** deve entregar um **.zip** com:

1. **5 (ou 10) músicas** em MP3/WAV geradas via API Suno.
2. **Arte de capa** em alta resolução (4K) gerada via Nano Banana 2, alinhada ao estilo.
3. **SEO.txt** (ou equivalente): título, descrição e tags formatadas para YouTube.
4. **YOUTUBE_READY.txt:** descrição viral com tracklist, timestamps, gatilhos de retenção e blocos de SEO.

Isso forma um **Kit de Canal de Música** completo, pronto para upload e monetização.

---

## 6. Resumo de arquivos e responsabilidades (para implementação)

| Camada | Arquivo / Local | Responsabilidade |
|--------|------------------|------------------|
| **Domain** | `app/music/domain/style_config.py`, `prompt_builder.py` | Value objects (StyleConfig); regras de camadas e Energia/Nostalgia → prompt técnico Suno (lógica pura, sem I/O) |
| **Application** | `app/music/application/use_cases/` (ex.: `generate_audio_prompt_use_case.py`, `generate_music_kit_use_case.py`) | Orquestração: domain + LLM + Suno + descrição viral e ZIP |
| **Infrastructure / Services** | `app/music/infrastructure/suno_client.py` ou `app/services/music_service.py` | Cliente Suno (`full_gen`), `generate_viral_description`, montagem do kit (ZIP) |
| **API** | `app/api/music.py` | Router: `POST /generate-music-kit`, `POST /generate-audio-prompt`; use cases com `db` |
| Frontend – mixer | `MusicStudioMixer.tsx` | Sliders (Energia, Nostalgia), época, combinador genérico, modo (Single/Album/Loop), botão GERAR |
| Frontend – player | `MusicBatchPlayer.tsx` | Lista de faixas, play/pause, download por faixa, botão “Baixar Kit completo (.ZIP)” |
| Frontend – integração | `lib/api/music.ts` | Chamadas a `/api/music/generate-music-kit` e relacionados |
| i18n | `locales/*.json` | Chaves Suno Master Studio, modos, botões, labels, player e download |

---

## 7. Testes (backend e frontend)

Testes devem ser previstos desde a implementação, seguindo o padrão já usado no repositório.

### Backend (API – Python)

- **Onde:** `tests/` na raiz do `apps/api` (ou `app/tests/` conforme convenção do projeto). Ex.: `tests/test_music_api.py`, `tests/test_use_case_generate_music_kit.py`, `tests/test_services/test_music_service.py` (se aplicável).
- **O que cobrir:**
  - **Domain:** `app/music/domain/prompt_builder.py` — testes unitários puros: dado um `StyleConfig` (gênero, energy=85, nostalgia=75, era, instrumental), o prompt gerado contém as tags de fidelidade, as camadas de energia/nostalgia e não contém I/O. Ex.: `test_prompt_includes_high_energy_tags_when_energy_above_80`, `test_prompt_includes_nostalgia_tags_when_nostalgia_above_70`.
  - **Use cases:** `GenerateAudioPromptUseCase`, `GenerateMusicKitUseCase` — mock de `db`, LLM service e Suno client; verificar que `execute(...)` chama os serviços corretos e retorna o DTO esperado (e que em caso de erro da API Suno o use case propaga ou trata conforme regra).
  - **API:** endpoints `POST /api/music/generate-audio-prompt` e `POST /api/music/generate-music-kit` — cliente autenticado, body válido retorna 200 e estrutura esperada; body inválido retorna 400; sem auth retorna 401. Opcional: mock do Suno para não depender da API externa nos testes.
- **Referência:** ver `tests/test_starter_api.py`, `tests/test_use_case_generate_modeled_script.py`, `tests/test_services/` e `docs/TEST_STATUS_UPDATE.md` para convenções do projeto.

### Frontend (Web – React/TypeScript)

- **Onde:** `apps/web/__tests__/` — ex.: `__tests__/components/dashboard/music-studio-mixer.test.tsx`, `__tests__/components/dashboard/music-batch-player.test.tsx`; se houver página dedicada, `__tests__/pages/music-studio-page.test.tsx`.
- **O que cobrir:**
  - **MusicStudioMixer:** renderiza sliders (Energia, Nostalgia), seletor de modo (Single/Full Album/YouTube Loop), botão "GERAR ÁLBUM VIRAL"; ao alterar sliders, valores são atualizados; ao clicar em gerar, chama a API (mock) com os parâmetros corretos (energy, nostalgia, mode, genre).
  - **MusicBatchPlayer:** recebe lista de `tracks` (mock); exibe título, duração e tags por faixa; botão Play/Pause altera estado; botão "Baixar Kit completo (.ZIP)" chama handler de download (mock).
  - **API client:** `lib/api/music.ts` — mock de `fetch`; funções que chamam `/api/music/generate-music-kit` enviam body correto e retornam dados no formato esperado pelo player.
- **Referência:** ver `__tests__/components/dashboard/kit-viral-dashboard.test.tsx` para padrão de mock de API e testes de componente com rota.

### Resumo de testes

| Escopo | Onde | Exemplos de testes |
|--------|------|--------------------|
| Domain (prompt builder) | `tests/` (Python) | Prompt contém tags por energy/nostalgia/era; sempre inclui fidelidade 44.1kHz |
| Use cases | `tests/test_use_case_*.py` | execute() com mocks retorna DTO; erro Suno propaga |
| API Music | `tests/test_music_api.py` | 200 com body válido; 400/401 quando aplicável |
| MusicStudioMixer | `apps/web/__tests__/components/...` | Render, sliders, botão gerar, chamada API mockada |
| MusicBatchPlayer | `apps/web/__tests__/components/...` | Lista de faixas, play/pause, botão download kit |
| API client music | `apps/web/__tests__/lib/api/` (se existir) | Request/response format |

---

## 8. Próximos passos sugeridos (ordem de implementação)

1. **Backend (domain):** criar `app/music/domain/style_config.py` e `prompt_builder.py` (camadas + regras Energia/Nostalgia); testes unitários do domain (sec. 7).
2. **Backend (infra/service):** cliente Suno (`full_gen`), mapeamento de resposta (URLs, duração).
3. **Backend (use cases):** `GenerateAudioPromptUseCase`, `GenerateMusicKitUseCase`; testes dos use cases com mocks.
4. **Backend (API):** router `app/api/music.py`, endpoint `POST /generate-music-kit` (e `POST /generate-audio-prompt`); testes de API (`test_music_api.py`).
5. **Backend:** `generate_viral_description` + YOUTUBE_READY.txt, SEO.txt; montagem do ZIP no use case ou no service.
6. **Frontend:** rota `/dashboard/music-studio` “Suno Master Studio”, componente `MusicStudioMixer`; testes do mixer e da página (sec. 7).
7. **Frontend:** `MusicBatchPlayer` + integração com resposta do batch; testes do player e do client `music.ts`.
8. **i18n e polish:** traduções (pt-BR, en, es), revisão de UX.

---

## 9. Status de implementação

Atualizado conforme o que já foi implementado no código.

| Item | Status | Observação |
|------|--------|------------|
| **0. Padrão domain** (domain, application, infrastructure, API) | ✅ Feito | `music/domain`, `music/application/use_cases`, `music/infrastructure/suno_client`, `api/music.py` |
| **2.1 Prompt técnico** (camadas, energia/nostalgia, gêneros) | ✅ Feito | `prompt_builder.py` + _SPATIAL_BY_GENRE (Lofi, Funk, Phonk, Trap, EDM, etc.) |
| **2.2 Chamada API Suno** (create_task, record-info, wait) | ✅ Feito | `SunoClient` + `POST /generate`, `GET /generate/record-info` |
| **2.3 Endpoint /generate-music-kit** (batch, metadata) | ✅ Feito | Batch N faixas, tracklist, `youtube_ready_txt`, `seo_txt`. Capa Nano Banana 2 ⏳ pendente |
| **2.4 Títulos por faixa via Gemini** | ⏳ Pendente | Opcional; hoje usa título retornado pelo Suno |
| **2.5 generate_viral_description** (YOUTUBE_READY.txt + SEO.txt) | ✅ Feito | `description_viral.py`: timestamps, gatilhos, SEO |
| **4. Integração Suno** | ✅ Feito | docs.sunoapi.org, /api/v1/generate + record-info |
| **5. Exportação ZIP** (MP3s + SEO.txt + YOUTUBE_READY) | ✅ Feito | `kit_zip.build_kit_zip`, `POST /api/music/build-kit-zip`; capa (Nano Banana 2) opcional ⏳ |
| **6. GenerateMusicKitUseCase** | ✅ Feito | Orquestra batch Suno + descrição viral + SEO; ZIP pendente |
| **6. Frontend** (MusicStudioMixer, MusicBatchPlayer, rota, client, i18n) | ✅ Feito | `/dashboard/music-studio`, mixer + player, `lib/api/music.ts`, i18n pt-BR/en/es |
| **7. Testes** (domain, API, mocks) | ✅ Feito | test_music_domain.py, test_music_api.py (generate-audio-prompt, generate com wait, generate-music-kit mockados) |
| **7. Testes** (use case GenerateMusicKit com mocks, frontend) | ⏳ Pendente | test_use_case_generate_music_kit.py; testes do mixer e player |
| **10. Import & Remix** (Audio-to-Audio) | ⏳ Pendente | Ver sec. 10 abaixo |

---

## 10. Import & Remix (Audio-to-Audio / Releitura Inteligente)

Funcionalidade que diferencia ferramentas profissionais: o usuário **importa um MP3** e o TubeQuant gera um **cover/remix em outro ritmo** usando o áudio como referência (Style Transfer). A API Suno suporta upload de arquivo e geração com referência.

### 10.1 Fluxo Backend

1. **Upload do MP3:** Enviar o arquivo para o endpoint de upload da API Suno (ex.: `api/v1/upload` ou equivalente em docs.sunoapi.org).
2. **Obter ID do áudio:** A API retorna um `audio_id` (ou `upload_id`) que serve como “semente” rítmica/melódica.
3. **Geração com referência:** Chamar o generate passando esse ID no parâmetro de referência (ex.: `audio_id` / `reference_audio_id`), junto com o prompt gerado por `build_suno_prompt`.

### 10.2 Domain: StyleConfig e Prompt Builder

- **Novo campo em StyleConfig:** `reference_audio_id: str | None`. Se presente, o prompt deve priorizar **textura e instrumentação** e menos “estrutura”, pois a estrutura virá do áudio importado.
- **Prompt Builder adaptado:** Com `reference_audio_id`, focar em tags de transformação (ex.: “heavy synth instrumentals”, “bossa nova rhythm”) em vez de descrever estrutura do zero.
- **Presets de transformação:** Dicionário no domain (ex.: `_REMIX_PRESETS`) mapeando preset_id → lista de tags para injetar no prompt quando o modo for “remix”.

### 10.3 Presets “The Remix Game” (one-click)

| Preset ID | Nome na UI | Tags / lógica do prompt | Vibe do resultado |
|-----------|------------|--------------------------|-------------------|
| `acoustic_soul` | Acoustic Soul | Remove batidas, violão nylon, piano Rhodes | Intimista, voz em destaque, elegante |
| `cyberpunk_drift` | Cyberpunk Drift | Synth agressivo, baixo distorcido, Phonk | Energético, futurista, “som de carro” |
| `bossa_nova_lounge` | Bossa Nova Lounge | Ritmo jazz brasileiro, vassourinha, flauta | Relaxante, sofisticado |
| `mandelao_808` | Mandelão 808 | Sub-bass, 808 pesados, agudos estalados | Funk pesado, “paredão” |
| `lofi_study_mix` | Lofi Study Mix | Low-pass, chuva, crackle de vinil | Nostálgico, calmo, canais Dark |

Implementação no backend: `_REMIX_PRESETS = { "cyberpunk_drift": [...], "bossa_nova_lounge": [...], ... }`. Ao selecionar um preset, o sistema força essas tags no `build_suno_prompt` (em modo remix).

### 10.4 Infra: SunoClient

- **Método `upload_audio(file_bytes, content_type)`** (ou equivalente): POST para o endpoint de upload da API; retorna `audio_id`.
- **Método `create_task`** (ou novo método `create_remix_task`): aceitar parâmetro opcional `reference_audio_id` / `audio_id` e incluir no payload da API para geração com referência.

### 10.5 API

- **POST /api/music/upload-audio:** Recebe multipart/form-data (arquivo MP3/WAV); chama Suno upload; retorna `{ "audio_id": "..." }`.
- **POST /api/music/generate-remix:** Body: `audio_id`, `remix_preset` (ou `genre_base`), opcional `influence` (0–100, fidelidade à melodia). Fluxo: build prompt (com preset) → create_task com reference_audio_id → retorna task_id ou, com wait, tracks.

### 10.6 Frontend: “The Remix Station”

- **Componente MusicRemixDropzone:**
  - Área de arrastar e soltar (ou file input) para MP3/WAV.
  - Após seleção: exibir nome do arquivo, status “Pronto para Remixar”, botão Remover.
  - **Slider “Fidelidade à melodia original”** (0–100%): influência do áudio original (acima de 70% mantém voz e notas; abaixo usa mais “vibe” e ritmo).
  - **Botão “GERAR REMIX PROFISSIONAL”:** dispara upload (se ainda não fez), depois chama generate-remix com audio_id e preset selecionado.
- **Presets one-click:** Após o arquivo ser carregado, exibir 5 cards (Acoustic Soul, Cyberpunk Drift, Bossa Nova Lounge, Mandelão 808, Lofi Study Mix). Usuário clica em um preset e pode gerar o remix com um clique.
- Integração na página do Music Studio: aba ou seção “Import & Remix” ao lado do mixer principal, ou sub-rota `/dashboard/music-studio/remix`.

### 10.7 Ordem de implementação (Import & Remix)

1. **Domain:** `reference_audio_id` em StyleConfig; `_REMIX_PRESETS` e lógica em `prompt_builder` para modo remix/preset.
2. **Infra:** `upload_audio` e extensão de `create_task` (ou `create_remix_task`) com `reference_audio_id` no payload (conforme doc Suno).
3. **API:** `POST /upload-audio`, `POST /generate-remix`; testes com mock.
4. **Frontend:** `MusicRemixDropzone`, presets, `lib/api/music.ts` (uploadAudio, generateRemix), i18n.

---

*Documento criado para guiar a implementação do TubeQuant Music / Suno Master Studio. Seguir o padrão domain (sec. 0) e incluir testes (sec. 7) desde o início. Atualizar este doc conforme decisões de API (Suno), estrutura de pastas e nomes de endpoints forem definidos.*
