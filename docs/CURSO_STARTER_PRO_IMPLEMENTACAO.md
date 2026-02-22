# Curso → TubeQuant: Guia de Implementação (Starter e Pro)

Documento que consolida ideias e dados extraídos de um curso sobre crescimento em YouTube e mapeia a implantação no **Starter AI** e no **Pro**, incluindo checklists, planos de 21 dias, exemplos de canais por nicho e RPM aproximado.

---

## 1. Resumo do conteúdo do curso

### 1.1 Plano “First 21 Days” (estrutura de 21 dias)

| Fase | Duração | Itens |
|------|---------|--------|
| **Escolher um nicho** | 3 dias | Escolher nicho (2d), Gerar nome do canal (1d) |
| **Configuração do canal** | 4 dias | Criar canal, Arte e logo, Otimizar canal, Processo de palavras-chave (1d cada) |
| **Gerar os primeiros 30 vídeos** | 11 dias | 30 ideias de vídeo (1d), Gerar vídeos (10d) |
| **Upload dos vídeos** | 3 dias | Upload como privado, Otimizar vídeos, Agendar vídeos (1d cada) |

**Uso no produto:**  
- **Starter:** Planos de conteúdo já cobrem 7/14/30 dias; essa estrutura de **21 dias** pode virar um **template de plano fixo** (“Plano 21 dias – lançamento”) ou um preset no wizard (além de 7/14/30).  
- **Pro:** Pode aparecer como “Modelo de lançamento” ou checklist de alto nível no dashboard.

---

### 1.2 Channel Optimization Checklist (configuração do canal)

Checklist para o usuário seguir ao configurar o canal:

- Criar conta Google
- Criar canal
- Adicionar foto de perfil
- Adicionar arte do canal (banner)
- Adicionar watermark
- Verificar canal com telefone
- Fazer verificação adicional
- Escrever descrição
- Escolher país
- Adicionar palavras-chave do canal
- Adicionar link de inscrição automática
- Escolher padrões de upload (categoria e idioma do vídeo)
- Se “feito para crianças”: configurar declaração
- Colocar seção “uploads mais populares”
- Gerenciar permissões

**Uso no produto:**  
- **Starter / Onboarding:** Tour ou wizard “Configurar seu canal” (ex.: após Descoberta ou primeiro login), com passos que espelham esse checklist; sem integração direta com YouTube API no início, apenas guia.  
- **Pro:** Opcionalmente, no futuro, marcar itens como “feito” via integração (ex.: checagem de descrição/keywords via API).

---

### 1.3 Video Optimization Checklist (otimização por vídeo)

Agrupado por: **Título**, **Tags**, **Descrição**, **Endscreens**.

**Título**

- Encontrar 3 títulos de vídeos populares relevantes
- Garantir que seja clicável e fácil de entender
- Incluir palavras-chave quando fizer sentido

**Tags**

- Incluir tag do título
- Tags específicas do vídeo
- Tags da categoria
- Tags da palavra-chave principal do canal

**Descrição**

- Parágrafo explicando o vídeo
- Incluir palavras-chave relevantes
- Incluir links de afiliados (se aplicável)
- Linkar 1–3 vídeos ou playlists relacionados
- Link do canal
- Link de inscrição
- Parágrafo “sobre” com palavras-chave do canal
- Links de redes sociais e site

**Endscreens**

- Adicionar ao menos um elemento de end screen (vídeo ou playlist)

**Uso no produto:**  
- **Starter – “Modelo de vídeo”:** Tela “Modelo de vídeo” ou “Otimização por vídeo” no gerador de conteúdo que mostra esse checklist; pode ser reutilizada ao expandir um dia do plano (título, hook, roteiro, CTA).  
- **Starter – Formatos por subnicho:** A API `GET /api/starter/subniches/{id}/formats` já entrega formatos recomendados; no front, exibir esses formatos **e** este checklist como “Boas práticas” ou “Checklist de publicação”.  
- **Pro:** Em análise de vídeo ou em “dicas por nicho”, incluir os mesmos tópicos (título, tags, descrição, end screen).

---

## 2. Dados: nichos, canais de exemplo e RPM

Do curso foram extraídas duas tabelas úteis:

1. **Nicho → até 3 canais de exemplo** (para inspiração e referência por nicho).
2. **Nicho → 1 canal de exemplo + RPM aproximado (USD)** (para CPM/earnings e priorização de nichos).

### 2.1 Onde usar no sistema

| Dado | Starter | Pro |
|------|--------|-----|
| **Canais de exemplo por nicho** | Wizard: “Canais de referência neste nicho” (links); tela de formatos/modelo de vídeo | Descoberta: sugerir canais similares; benchmarking |
| **RPM por nicho** | Opcional: badge “RPM típico” no nicho (se não for confundir com “ganhos garantidos”) | **Estimativa de ganhos:** usar como fallback ou benchmark quando não houver CPM por país; exibir em “Descoberta” e “Earnings” |

### 2.2 Dados estruturados (já criados)

Foram gerados dois JSONs a partir das tabelas do curso, para uso em seed ou referência:

| Arquivo | Descrição |
|---------|-----------|
| `docs/data/niche_example_channels.json` | Lista de nichos com 1–3 canais de exemplo (URLs). Uso: wizard Starter, Descoberta Pro. |
| `docs/data/niche_rpm_benchmark.json` | Nichos com canal de exemplo e RPM aproximado (USD) por categoria. Uso: Pro (earnings/CPM), relatórios. |

Próximos passos técnicos:

- **Starter:** Script de seed (ou endpoint) que lê `niche_example_channels.json` e associa a `niches`/`subniches` por nome; exibir “Canais de referência” no wizard ou na tela de formatos.
- **Pro:** Carregar `niche_rpm_benchmark.json` para exibir “RPM típico” por nicho na Descoberta ou na estimativa de ganhos (fallback quando não houver CPM por país).

---

## 3. Priorização de implementação

### 3.1 Starter

| Prioridade | Item | Descrição breve |
|------------|------|------------------|
| **P1** | Planos 7/14/30 dias | Já em andamento (backend + wizard). |
| **P1** | Tela “Modelo de vídeo” | ✅ Implementado: passo 6 do wizard renomeado para “Modelo de Vídeo”; exibe formatos do subnicho + **Checklist de otimização do vídeo** (Título, Tags, Descrição, End screens) em card abaixo. |
| **P2** | CTA “Próximo passo” após wizard | Após gerar plano: “Abrir meu plano de X dias” / “Ver exemplos de vídeos” com redirect correto (em implementação). |
| **P2** | Canais de exemplo por nicho | ✅ Implementado: `GET /api/starter/niches/example-channels?niche=Name`, dados em `app/data/niche_example_channels.json`; passo “Modelo de Vídeo” do wizard exibe “Canais de referência neste nicho” com links. |
| **P3** | Template “21 dias” | Opcional: preset de plano de 21 dias (Choose Niche → Channel Setup → First 30 Videos → Upload) como variante do plano de conteúdo. |
| **P3** | Channel Optimization Checklist | ✅ Implementado: bloco “Checklist: configurar seu canal” na página Ajuda do dashboard (15 itens do curso). |

### 3.2 Pro

| Prioridade | Item | Descrição breve |
|------------|------|------------------|
| **P1** | RPM por nicho (benchmark) | ✅ Implementado: `GET /api/starter/niches/rpm-benchmark?niche=Name`, dados em `app/data/niche_rpm_benchmark.json`; wizard exibe “RPM típico neste nicho: $X / 1k views” no passo Modelo de Vídeo. Pro pode consumir o mesmo endpoint. |
| **P2** | Canais de exemplo na Descoberta | Na análise por nicho ou em “canais similares”, incluir sugestões de canais de exemplo (dados do curso). |
| **P3** | Video Optimization no Pro | Reutilizar o mesmo checklist (título, tags, descrição, end screen) em dicas de otimização ou em relatórios por vídeo. |

### 3.3 Onboarding / Descoberta (comum)

| Prioridade | Item | Descrição breve |
|------------|------|------------------|
| **P2** | Configurar API key no primeiro uso | Na Descoberta, se não houver API key: modal/wizard “Configurar YouTube API” e redirect para Configurações (já previsto no roadmap). |
| **P3** | Tour rápido no dashboard | Tour “Rastreador”, “Planos”, “Descoberta” para novos usuários. |

---

## 4. Estrutura de dados sugerida (backend)

### 4.1 Canais de exemplo por nicho

- **Opção A (simples):** JSON em repositório (ex.: `data/niche_example_channels.json`) carregado pela API ou pelo front.
- **Opção B (persistido):** Nova tabela `niche_example_channels` com `niche_id` (ou `subniche_id`), `channel_url`, `label` (ex.: “Example 1”), `display_order`.

### 4.2 RPM de referência por nicho

- **Opção A:** JSON `data/niche_rpm_benchmark.json` (niche name ou id → RPM USD).
- **Opção B:** Coluna `rpm_benchmark_usd` em `niches` ou `niche_scores`; ou tabela `niche_rpm_benchmarks` (niche_id, rpm_usd, source, updated_at).

Endpoints possíveis:

- `GET /api/starter/niches/{id}/example-channels` → lista de URLs/labels.
- `GET /api/starter/niches/{id}/rpm-benchmark` ou uso interno no Pro em earnings/descoberta.

---

## 5. Referência rápida: checklists em texto

Para copiar/colar em UI ou ajuda in-app:

**Channel Optimization (resumo)**  
Criar conta Google → Criar canal → Foto de perfil → Arte do canal → Watermark → Verificar canal (telefone + extra) → Descrição → País → Palavras-chave do canal → Link de inscrição → Padrões de upload (categoria/idioma) → “Feito para crianças” (se aplicável) → Seção “uploads mais populares” → Permissões.

**Video Optimization (resumo)**  
**Título:** 3 títulos populares de referência; clicável; palavras-chave. **Tags:** tag do título; tags do vídeo; da categoria; palavra-chave do canal. **Descrição:** parágrafo do vídeo; palavras-chave; afiliados; 1–3 links relacionados; canal; inscrição; sobre + palavras-chave; redes/site. **Endscreens:** pelo menos um elemento (vídeo/playlist).

---

## 6. Onde ver as mudanças no front

Tudo fica **dentro do Dashboard**. Abra o app, faça login e use o **menu lateral (sidebar)** ou as URLs abaixo.

### 6.1 Starter AI (wizard) — passo “Modelo de Vídeo”

**Como chegar:**
1. No menu lateral, clique em **“Starter AI”** (ícone de raio) **ou** acesse: `http://localhost:3000/dashboard/starter-wizard` (ou seu domínio).
2. Avance os passos: **Objetivo** → **Tempo** → **Localização** → **Ver Recomendações** → escolha um **Nicho** → escolha um **Subnicho**.
3. No **passo 6** (agora chamado **“Modelo de Vídeo”**) você verá:
   - **Duração do plano:** botões **7 dias**, **14 dias**, **30 dias**.
   - **Canais de referência neste nicho:** até 3 links “Canal 1”, “Canal 2” (quando o nicho tiver dados; ex.: Gaming, Tech Tutorials, Investing).
   - **RPM típico neste nicho:** badge tipo “$6.00 / 1k views” (quando houver no JSON).
   - **Formatos de Vídeo Recomendados:** cards do subnicho (ou fallback).
   - **Checklist de otimização do vídeo:** card com Título, Tags, Descrição, End screens.
4. O botão desse passo é **“Gerar meu plano”**; ao clicar, o plano é criado com 7, 14 ou 30 dias conforme escolhido.
5. No **passo 7** o botão vira **“Abrir meu plano”** e leva para Planos de Conteúdo com o plano já aberto.

**Arquivo no código:** `apps/web/components/dashboard/starter-wizard.tsx`

---

### 6.2 Planos de Conteúdo (7 / 14 / 30 e abrir plano)

**Como chegar:**
1. Menu lateral → **“Planos de Conteúdo”** **ou** URL: `http://localhost:3000/dashboard/content-plans`.
2. Se já existir pelo menos um plano, aparece o bloco **“Novo plano rápido”**.
3. Em **“Quantos dias?”** devem aparecer **três** botões: **7 dias**, **14 dias**, **30 dias** (antes eram só 7 e 30).
4. Se você vier do wizard após gerar um plano com `?open=ID`, a página abre já com esse plano selecionado no painel da direita.

**Arquivo no código:** `apps/web/components/dashboard/content-plans.tsx`

---

### 6.3 Ajuda — Checklist “Configurar canal”

**Como chegar:**
1. Menu lateral → **“Ajuda”** (ícone de interrogação) **ou** URL: `http://localhost:3000/dashboard/ajuda`.
2. Role a página. Entre **FAQ** e **Dicas Rápidas** há um bloco novo:
   - **“Checklist: configurar seu canal”** (ícone YouTube).
   - Lista com os 15 itens do curso (criar conta Google, canal, arte, watermark, verificação, descrição, etc.).

**Arquivo no código:** `apps/web/components/dashboard/ajuda/ajuda-checklist-canal.tsx` (e uso em `ajuda-page.tsx`).

---

### Resumo rápido

| O quê | Onde no app | URL (exemplo) |
|-------|-------------|----------------|
| Modelo de Vídeo, 7/14/30 dias, canais de exemplo, RPM, checklist de vídeo | Starter AI → avançar até o **passo 6** | `/dashboard/starter-wizard` |
| Opção 14 dias e abrir plano ao voltar do wizard | Planos de Conteúdo | `/dashboard/content-plans` |
| Checklist configurar canal | Ajuda | `/dashboard/ajuda` |

Se o menu lateral não mostrar “Starter AI” ou “Ajuda”, pode ser que o layout use outra navegação (ex.: abas no topo). Nesse caso, use as URLs diretas acima.

---

## 7. Próximos passos práticos

1. **Imediato:** Manter foco em planos 7/14/30, health check e CTA pós-wizard (já em desenvolvimento).  
2. **Curto prazo:** Tela “Modelo de vídeo” já implementada no passo 6 do wizard.  
3. **Dados:** JSONs em `app/data/` e `docs/data/`; endpoints `example-channels` e `rpm-benchmark` ativos.  
4. **Médio prazo:** RPM por nicho na Descoberta/Pro; modal API key na Descoberta; tour no dashboard.

Este documento pode ser atualizado conforme as prioridades de produto e o andamento da implementação.
