# Central do Kit Viral (Mission Control)

Página única de **entrega do conteúdo** gerado pela IA: roteiro, áudio e estratégia de thumbnail em um só lugar, prontos para "copia e cola". É o momento "UAU" do SaaS — onde o usuário sente que a assinatura valeu cada centavo.

---

## Objetivo

Em vez do usuário baixar um arquivo e procurar outro, a **Central do Kit Viral** concentra tudo que a IA gerou (Motor C + Motor E) em uma view estilo **Mission Control**, organizada e pronta para uso.

**Fluxo do sistema:** Analisa → Modela → Gera → **Entrega** (Kit Viral).

---

## O que foi implementado

### 1. Rota e navegação

- **Rota:** `/dashboard/kit-viral`
- **PageId:** `kit-viral`
- **Título:** "Central do Kit Viral" — _Roteiro, áudio e estratégia de thumb em um só lugar_
- **Sidebar:** item "Central do Kit" no grupo Creator (ícone Package), logo após "Gerador de Conteúdo AI"

### 2. Componente `KitViralDashboard`

**Arquivo:** `apps/web/components/dashboard/kit-viral-dashboard.tsx`

- **Storage:** dados do kit em `sessionStorage` sob a chave `tubequant_kit_viral` (`KIT_VIRAL_STORAGE_KEY`).
- **Payload (`KitViralPayload`):** `script`, `formatted_script`, `narration_ready_text`, `niche`, `subniche`, `language`, `topic`, `thumbnail_concept`, `thumbnail_text`, `thumbnail_colors`, `audio_url` (opcional), `visual_scenes` (Motor F, opcional), `generated_image_url`, `generated_image_download_url`, `scene_previews` (previews das cenas do Guia de Produção), `updated_at`.

**Funções exportadas:**

- `loadKitFromStorage()` — lê o kit do `sessionStorage` (uso interno do componente).
- `saveKitToStorage(payload)` — grava o kit no `sessionStorage`; usada pelo Gerador de Script ao clicar em "Abrir Central do Kit".

### 3. Layout (split-screen)

#### Header de sucesso

- Título: **🚀 Seu Kit Viral está Pronto!**
- Badge do nicho (ex.: Tecnologia | Subnicho) e badge de país (ex.: 🇧🇷 BR, 🇺🇸 Global).
- Botão **"Gerar nova variação"** — link para `/dashboard/gerador-conteudo` (gasta mais 1 crédito ao gerar de novo).

#### Coluna esquerda: Script e áudio (Motor C + ElevenLabs)

- **Áudio (ElevenLabs):**
  - Botão **"Copiar texto limpo"** — copia `narration_ready_text` (ou `script`) para colar no ElevenLabs/Play.ht.
  - Se existir `audio_url`: player de áudio + link **"Download Narração"** (MP3).
  - Se não existir áudio: texto explicando que o usuário pode colar o texto no ElevenLabs.
- **Roteiro:**
  - Exibição do roteiro formatado (com marcadores [GANCHO], [DESENVOLVIMENTO], etc.).
  - Botão **"Copiar texto limpo"** no topo do card.

#### Coluna direita: Estratégia visual (Motor E – híbrido)

- **Geração de thumbnail com IA:**
  - Seletor **Standard (Imagen 4)** / **Pro (Nano Banana 2)** / **Cloudflare (Workers AI)**. Ver **docs/MOTOR_E_THUMBNAIL_HYBRID.md** e **docs/CLOUDFLARE_IMAGE_STORAGE_PREVIEWS.md**.
  - Botão **"Gerar Thumbnail Viral com IA"**; **"Baixar imagem"** quando a thumb foi salva no storage.
  - Exibição do modelo usado e quota restante (Standard/Pro).
- **Preview de thumb:** frase de impacto (`thumbnail_text`), conceito (`thumbnail_concept`), cores sugeridas (`thumbnail_colors`).
- **Ações:** Prompt da thumb, Abrir no Midjourney, Abrir no DALL·E, Download Thumbnail.
- **Simulador de CTR (Motor G):** análise thumb + título (nota 0–100, dicas). Ver **docs/MOTOR_G_CTR_PREDICTOR.md**.

Se não houver dados de thumbnail, exibe mensagem orientando a usar o CTR Advisor no Meu Lançamento ou descrever conceito e texto.

#### Rodapé: Checklist de postagem

Checklist visual (estado local, sem persistência em backend):

1. [ ] Roteiro gerado e revisado.
2. [ ] Áudio baixado (ElevenLabs).
3. [ ] Thumbnail criada seguindo a estratégia.
4. [ ] Vídeo pronto para dominar o algoritmo.

Cada item é um toggle; ao marcar, exibe ícone de concluído (CheckCircle2).

### 4. Estado vazio

Quando não há kit no storage (nenhum roteiro gerado ainda):

- Mensagem: **"Nenhum kit ainda"**.
- Texto: _Gere um roteiro no Gerador de Conteúdo e clique em "Abrir Central do Kit" para ver seu Kit Viral aqui._
- Botão: **"Ir para Gerador de Conteúdo"** → `/dashboard/gerador-conteudo`.

### 5. Integração com o Gerador de Script

No **Script Generator** (`script-generator.tsx`), após gerar o script:

- Botão **"Abrir Central do Kit"** (destaque).
- Ao clicar:
  - Chama `saveKitToStorage({ script, formatted_script, narration_ready_text, niche, subniche, language, topic })`.
  - Navega para `/dashboard/kit-viral`.

O kit pode ser enriquecido depois com `thumbnail_concept` e `thumbnail_text` (por exemplo, ao integrar com o CTR Advisor ou uma tela de estratégia de thumb que grave no mesmo payload).

---

## Dados do kit (Motor E / CTR Advisor)

A estratégia de thumbnail (Motor E) hoje vem do **CTR Advisor** no Meu Lançamento. Para aparecer na Central do Kit, é possível:

- **Opção A:** Na mesma sessão, após gerar o script, o usuário usa o CTR Advisor com o título do vídeo e os campos `thumbnail_concept` e `thumbnail_text` podem ser salvos no mesmo payload do kit (fluxo a implementar ou já integrado conforme evolução).
- **Opção B:** Na Central do Kit, um botão "Gerar estratégia de thumb" chama o endpoint do CTR Advisor com o `topic` do kit e atualiza o payload no storage.

O payload já está preparado com `thumbnail_concept`, `thumbnail_text` e `thumbnail_colors`.

---

## Motor F: Guia Visual de Cenas (Scene Visualizer)

Na Central do Kit Viral há uma seção **"Guia Viral de Produção"** (tempo, narração, prompt B-Roll). O usuário clica em **"Gerar guia visual de cenas"**; o front chama `POST /api/llm/generate-visual-script` com o roteiro do kit. A IA devolve cenas com `timestamp_estimated`, narração e prompt B-Roll. A tabela inclui a coluna **"Preview"**: por linha é possível **"Gerar imagem"** (Cloudflare Worker); a preview fica visível na tabela e pode ser baixada. As previews são guardadas em `kit.scene_previews` (sessionStorage). Ver **docs/CLOUDFLARE_IMAGE_STORAGE_PREVIEWS.md**.

---

## i18n

Chaves em `kitViral` (pt-BR, en, es):

- `emptyTitle`, `emptyDesc`, `goToGenerator`
- `headerTitle`, `newVariation`, `openKit`
- `audioSection`, `copyNarration`, `scriptSection`, `copyClean`, `audioHint`, `downloadNarration`
- `thumbSection`, `suggestedColors`, `copyThumbPrompt`, `openMidjourney`, `openDalle`, `noThumbYet`
- `checklistTitle`, `checkScript`, `checkAudio`, `checkThumb`, `checkReady`

Uso de `common.copied` para "Copiado!" nos botões de copiar.

---

## Resumo

| Item                             | Onde está                                            |
| -------------------------------- | ---------------------------------------------------- |
| Página                           | `/dashboard/kit-viral` → `KitViralDashboard`         |
| Storage                          | `sessionStorage` key `tubequant_kit_viral`           |
| Salvar kit                       | `saveKitToStorage()` — chamado pelo Script Generator |
| Gerar nova variação              | Link para Gerador de Conteúdo                        |
| Checklist                        | Estado local no componente (checkboxes visuais)      |
| Thumb prompt (Midjourney/DALL·E) | `buildThumbPrompt(concept, text)` no componente      |

---

## Integração com Meu Lançamento

Nos **Dias 9–18** (Meu Lançamento), em cada um dos 3 vídeos do dia há a seção **"Kit do vídeo"** com:

- **Gerar guia de cenas** — chama o Motor F, salva `visual_scenes` no storage e redireciona para o Kit Viral.
- **Gerar thumbnail** — chama o Motor E (Standard), salva `generated_image_url` no storage e redireciona para o Kit Viral.
- **Copiar para ElevenLabs** — copia o roteiro para a área de transferência (colar no ElevenLabs ou Play.ht).
- **Abrir no Kit Viral** — preenche o storage com script, título, nicho e conceito/texto do CTR Advisor e navega para `/dashboard/kit-viral`.

Assim o usuário acessa cenas, thumb e áudio (ElevenLabs) direto do fluxo do lançamento, sem precisar abrir o Gerador de Conteúdo separadamente.

---

## Documentação dos motores

- **Motor E (thumbnail híbrido):** docs/MOTOR_E_THUMBNAIL_HYBRID.md
- **Motor F (guia de cenas):** docs/MOTOR_F_SCENE_VISUALIZER.md
- **Motor G (CTR Predictor):** docs/MOTOR_G_CTR_PREDICTOR.md

Integração futura com API ElevenLabs (gerar áudio em 1 clique e preencher `audio_url`) está alinhada com esta estrutura.
