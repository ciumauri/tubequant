# Documentação TubeQuant (`docs/`)

Índice curado da pasta **`docs/`** na raiz do monorepo. Documentação adicional vive em **`apps/api/docs/`** (ex.: RunPod) e **`apps/web/`** (deploy).

---

## Visão unificada (funcionalidades)

| Documento | Conteúdo |
|------------|-----------|
| [**FUNCIONALIDADES_SISTEMA.md**](./FUNCIONALIDADES_SISTEMA.md) | **Inventário resumido** de tudo o que existe (web + API + integrações) num só sítio; ponto de partida antes dos docs temáticos. |

---

## Início rápido

| Documento | Conteúdo |
|------------|-----------|
| [SISTEMA_FUNCIONAL.md](./SISTEMA_FUNCIONAL.md) | Visão geral legada do Starter AI / dashboard (contexto histórico). |
| [GUIA_USUARIO.md](./GUIA_USUARIO.md) | Guia do utilizador (fluxos principais do produto). |
| [MAKEFILE.md](./MAKEFILE.md) | Comandos úteis do Makefile. |
| [MIGRATIONS.md](./MIGRATIONS.md) | Migrações de base de dados. |

---

## Arquitetura Starter / Pro

| Documento | Conteúdo |
|------------|-----------|
| [TubeQuant_Starter_Arquitetura_Tecnica.md](./TubeQuant_Starter_Arquitetura_Tecnica.md) | Arquitetura técnica do módulo Starter. |
| [TubeQuant_Pro_Arquitetura_Tecnica.md](./TubeQuant_Pro_Arquitetura_Tecnica.md) | Arquitetura técnica Pro / extensões. |
| [FASE_0_Auditoria_Arquitetura.md](./FASE_0_Auditoria_Arquitetura.md) | Auditoria inicial de serviços e responsabilidades. |

---

## Roadmap, Meu Lançamento e modelagem

| Documento | Conteúdo |
|------------|-----------|
| [TUBEQUANT_INTEGRATED_ROADMAP_V2.md](./TUBEQUANT_INTEGRATED_ROADMAP_V2.md) | Roadmap integrado (fases, `/dashboard/my-launch`). |
| [ESTRATEGIA_MY_LAUNCH_3_IDEIAS_POR_DIA.md](./ESTRATEGIA_MY_LAUNCH_3_IDEIAS_POR_DIA.md) | Estratégia 3 ideias/dia, bloqueio por dia, persistência em `plan_json`. |
| [MODELING_ENGINE.md](./MODELING_ENGINE.md) | Motor de modelagem (Outlier, ganchos, roteiros em 4 blocos, API, UI em `my-launch`). |
| [CENTRAL_KIT_VIRAL.md](./CENTRAL_KIT_VIRAL.md) | Central Kit Viral (entrega roteiro + thumbnail + fluxo para Kit). |

**Código UI principal (Dias 9–18):** `apps/web/app/dashboard/my-launch/page.tsx`  
**API de plano / roteiros:** `apps/api/app/api/starter.py` (ex.: geração por dia), `apps/api/app/api/llm.py`.

---

## LLM, BYOK e vídeo (RunPod)

| Documento | Conteúdo |
|------------|-----------|
| [LLM_Multi_Provider_Setup.md](./LLM_Multi_Provider_Setup.md) | Provedores BYOK, endpoints `/api/llm/*`, segurança. |
| [STARTER_AI_SETUP.md](./STARTER_AI_SETUP.md) | Configuração Starter AI. |
| [../apps/api/docs/runpod_script_refinery.md](../apps/api/docs/runpod_script_refinery.md) | RunPod (vídeo + refinaria de roteiro / chave de plataforma no admin). |

Serviço central de chamadas LLM: `apps/api/app/services/hybrid_llm_service.py`.

---

## Motores e pipelines (referência técnica)

| Área | Documento |
|------|-----------|
| Roteiro / retenção / ElevenLabs | [MOTOR_C_SCRIPT_RETENCAO_E_ELEVENLABS.md](./MOTOR_C_SCRIPT_RETENCAO_E_ELEVENLABS.md) |
| Thumbnails / hybrid | [MOTOR_E_THUMBNAIL_HYBRID.md](./MOTOR_E_THUMBNAIL_HYBRID.md) |
| Cenas / visualizer | [MOTOR_F_SCENE_VISUALIZER.md](./MOTOR_F_SCENE_VISUALIZER.md) |
| CTR / títulos | [MOTOR_G_CTR_PREDICTOR.md](./MOTOR_G_CTR_PREDICTOR.md) |
| Guia determinístico | [TUBEQUANT_DETERMINISTIC_GUIDE.md](./TUBEQUANT_DETERMINISTIC_GUIDE.md) |
| JSON geração vídeo | [VIDEO_GENERATION_JSON.md](./VIDEO_GENERATION_JSON.md) |
| Stock B-roll | [STOCK_VIDEO_PIPELINE.md](./STOCK_VIDEO_PIPELINE.md) |
| Stock sem API (arquit. scraper) | [SITES-STOCK-VIDEOS.md](./SITES-STOCK-VIDEOS.md) |
| Imagens async | [IMAGE_ASYNC_FLOW.md](./IMAGE_ASYNC_FLOW.md) |
| Cloudflare previews | [CLOUDFLARE_IMAGE_STORAGE_PREVIEWS.md](./CLOUDFLARE_IMAGE_STORAGE_PREVIEWS.md) |
| Thumbnails (análise) | [THUMBNAIL_ENGINE_ANALISE_E_MELHORIAS.md](./THUMBNAIL_ENGINE_ANALISE_E_MELHORIAS.md) |
| Áudio / TTS | [AUDIO_MODULE.md](./AUDIO_MODULE.md) |
| Música Suno | [TUBEQUANT_MUSIC_SUNO_MASTER_STUDIO.md](./TUBEQUANT_MUSIC_SUNO_MASTER_STUDIO.md) |

---

## Deploy, CI e segurança

| Documento | Conteúdo |
|------------|-----------|
| [CI_CD_SETUP.md](./CI_CD_SETUP.md) | CI/CD. |
| [CHECKLIST_BLINDAGEM_DEPLOY.md](./CHECKLIST_BLINDAGEM_DEPLOY.md) | Checklist de deploy e BYOK. |
| [NGINX_SSL_SETUP.md](./NGINX_SSL_SETUP.md) | Nginx + SSL. |
| [DEPLOY_PRODUCAO_NGINX_SSL.md](./DEPLOY_PRODUCAO_NGINX_SSL.md) | Deploy produção. |
| [CLOUDFLARE_TUNNEL.md](./CLOUDFLARE_TUNNEL.md) | Cloudflare Tunnel. |

---

## Planos de conteúdo, nichos e dados

| Documento | Conteúdo |
|------------|-----------|
| [SPEC_PLANOS_CONTEUDO_7DIAS.md](./SPEC_PLANOS_CONTEUDO_7DIAS.md) | Especificação planos 7 dias. |
| [FLUXO_PLANOS_CONTEUDO_LEIGO.md](./FLUXO_PLANOS_CONTEUDO_LEIGO.md) | Fluxo “leigo” de planos. |
| [CATEGORIA_VS_NICHO.md](./CATEGORIA_VS_NICHO.md) | Categoria vs nicho. |
| [CARREGAMENTO_DADOS_YOUTUBE.md](./CARREGAMENTO_DADOS_YOUTUBE.md) | Carregamento de dados YouTube. |
| [SCRAPER_SCHEDULER.md](./SCRAPER_SCHEDULER.md) | Agendador de scrapers. |
| [STARTER_LEIGO_SEM_DADOS_YOUTUBE.md](./STARTER_LEIGO_SEM_DADOS_YOUTUBE.md) | Starter sem dados. |
| [EARNINGS_ESTIMATOR_CALCULO.md](./EARNINGS_ESTIMATOR_CALCULO.md) | Cálculo earnings estimator. |
| [DASHBOARD_ANALISE.md](./DASHBOARD_ANALISE.md) | Análise dashboard. |

**Dados estáticos:** [data/niche_rpm_benchmark.json](./data/niche_rpm_benchmark.json), [data/niche_example_channels.json](./data/niche_example_channels.json).

---

## Pagamentos e produto

| Documento | Conteúdo |
|------------|-----------|
| [STRIPE_SDK_INTEGRATION.md](./STRIPE_SDK_INTEGRATION.md) | Stripe. |
| [ADMIN_SIDEBAR_MODULES.md](./ADMIN_SIDEBAR_MODULES.md) | Módulos sidebar admin. |
| [CURSO_STARTER_PRO_IMPLEMENTACAO.md](./CURSO_STARTER_PRO_IMPLEMENTACAO.md) | Curso Starter Pro. |
| [FASE_7_Checklist_Validacao.md](./FASE_7_Checklist_Validacao.md) | Checklist validação Fase 7. |

---

## Frontend

| Documento | Conteúdo |
|------------|-----------|
| [IMPLEMENTACAO_FRONTEND.md](./IMPLEMENTACAO_FRONTEND.md) | Notas de implementação frontend. |

---

## Consolidação (2026-04)

Foram **removidos** ficheiros com nomes inválidos ou duplicados de planos antigos / relatórios de teste desatualizados, para reduzir ruído. O histórico completo permanece no Git.

**Removidos:** rascunhos com `#` / `###` no nome; `TEST_STATUS_*.md`; `PLANO_INTEGRACAO_LLM_STARTER.md` (integração LLM já coberta em `LLM_Multi_Provider_Setup.md` + código); `ALINHAMENTO_SPEC_PLANOS.md` (tabela de lacunas obsoleta face à spec em `SPEC_PLANOS_CONTEUDO_7DIAS.md`).

Novos documentos devem usar **nomes em ASCII** (`ASSUNTO_DESCRITIVO.md`) e, quando possível, **uma fonte canónica** por tema, com links a partir deste README.
