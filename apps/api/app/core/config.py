"""Configuração da aplicação. Nenhuma API key (Gemini, OpenAI, Groq, YouTube, etc.)
deve ser hardcoded: todas vêm de variáveis de ambiente via BaseSettings (ex.: GEMINI_API_KEY,
YOUTUBE_API_KEY, NANO_BANANA_API_KEY). Para chaves BYOK do usuário, usar app.services.hybrid_llm_service."""
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "TubeQuant"
    debug: bool = False
    environment: str = "development"

    database_url: str = "postgresql://user:password@localhost:5432/tubequant"

    # JWT
    secret_key: str = "your-secret-key-change-in-production"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 1440  # 24h
    refresh_token_expire_days: int = 30

    # YouTube APIs (3 distintas):
    # 1) Data API v3: canais, vídeos, playlists, busca — API key.
    # 2) Analytics API: reports.query, métricas, dimensões — OAuth 2.0.
    #    https://developers.google.com/youtube/analytics/reference
    # 3) Reporting API: jobs de relatórios em massa, download — OAuth 2.0.
    #    https://developers.google.com/youtube/reporting/v1/reference/rest
    youtube_api_key: str = ""  # Data API v3 (quota: 10k units/day)

    # PicoClaw (agente local, "bare metal")
    # Por defeito, invocamos `picoclaw` via subprocesso (sem "mock"). Se não existir, falha com 503 no Meu Lançamento.
    picoclaw_bin: str = "picoclaw"  # override: PICOCLAW_BIN
    picoclaw_config_path: str = ""  # opcional; override: PICOCLAW_CONFIG
    # Se definido, a API chama `docker exec -i <container> picoclaw agent ...` (imagem oficial no Compose).
    picoclaw_docker_container: str = ""  # PICOCLAW_DOCKER_CONTAINER, ex.: tubequant-picoclaw-gateway
    picoclaw_docker_bin: str = "docker"  # PICOCLAW_DOCKER_BIN

    # Redis (Celery broker, lock para scrapers)
    redis_url: str = "redis://localhost:6379/0"
    enable_redis: bool = True  # Se False, usa Postgres advisory lock para scrapers

    # Scraper scheduler
    default_scraper_interval_days: int = 7

    # Discovery cache (youtube_video_discovery_cache) — job refresco / purga
    discovery_cache_purge_days: int = 7
    discovery_cache_max_refresh_per_run: int = 200
    # Por run: canais com vídeos sem inscritos / sem refresh de métricas → atualiza TODOS os vídeos do canal.
    discovery_cache_max_channels_sub_refresh_per_run: int = 300
    # Ingestão em massa (/jobs/warm-discovery-cache): CSV ISO 3166-1 alpha-2; vazio = lista interna (~90 mercados).
    discovery_cache_warm_regions: str = ""
    discovery_cache_warm_limit_per_region: int = 50
    discovery_cache_warm_sleep_sec: float = 0.85
    # Mínimo de views na ingestão warm/seed (0 = sem corte local). Default mais baixo
    # para o índice de referência crescer (~1000+ linhas com warm + Data API).
    discovery_cache_warm_min_views: int = 1000
    # Segunda fase warm: ~15 ISOs × até N queries (default 10 = 150 buscas).
    discovery_cache_warm_enable_niche_pass: bool = True
    discovery_cache_warm_niche_regions: str = ""
    discovery_cache_warm_niche_queries: str = ""
    discovery_cache_warm_max_niches_per_job: int = 10
    # False = mais linhas por região (uploads recentes); True = apenas gate outliers na busca live.
    discovery_cache_warm_outliers_only: bool = False

    # Registo de pesquisas manuais (para job seed usar termos mais buscados)
    discovery_cache_track_search_popularity: bool = True
    # Job Celery/manual: ingestão pelas queries populares (+ extras em PIPE)
    discovery_cache_seed_job_enabled: bool = True
    discovery_cache_seed_from_popularity_limit: int = 10
    discovery_cache_seed_queries_extra: str = ""
    discovery_cache_seed_regions: str = ""

    # Classificação faceless no índice (heurística na ingestão + YouTube API + LLM interno)
    discovery_faceless_llm_enabled: bool = True
    discovery_faceless_llm_batch_per_run: int = 50
    discovery_faceless_heuristic_batch_per_run: int = 500
    # UUID opcional: fila BYOK desse utilizador no job Celery (senão primeira config ativa)
    discovery_faceless_llm_user_id: str = ""
    # Legado — mantido False; PicoClaw não é usado no discovery
    discovery_faceless_picoclaw_enabled: bool = False
    discovery_faceless_picoclaw_batch_per_run: int = 0

    # Google OAuth 2.0 (login com Google)
    google_oauth_client_id: str = ""
    google_oauth_client_secret: str = ""
    google_oauth_redirect_uri: str = "http://localhost:3001/auth/google/callback"

    # Custom Search JSON API (Programmable Search Engine) — pesquisa de imagens.
    # Painel: https://programmablesearchengine.google.com/ — ativar «pesquisar na web inteira» e «pesquisa de imagem».
    # API: https://developers.google.com/custom-search/v1/using_rest (searchType=image). Chave em APIs & Services → Credentials.
    google_custom_search_api_key: str = ""
    google_custom_search_engine_id: str = ""  # parâmetro cx do motor criado no painel

    # CORS: origens permitidas separadas por vírgula. Inclua o front (ex: Vercel) e a URL do túnel se usar Cloudflare Tunnel.
    # Ex.: https://tubequant.vercel.app,https://xxx.trycloudflare.com
    cors_origins: str = "http://localhost:3000,http://localhost:3001,http://127.0.0.1:3000,http://127.0.0.1:3001"
    # Opcional: uma única origem do front (é acrescentada à lista). Ex: FRONTEND_ORIGIN=https://tubequant.vercel.app
    frontend_origin: str = ""

    # Token para endpoints de jobs agendados (cron, etc)
    jobs_token: str = ""

    # Cotação BRL/USD para converter ganhos estimados (em reais) para dólar. Ex.: 5.5 = 1 USD = 5.5 BRL.
    # Ganhos são calculados em BRL e divididos por este valor para exibir em USD. Padrão 5.0 se não definido.
    usd_brl_exchange_rate: float = 5.0

    # Quando a API está atrás de um proxy com prefixo (ex: nginx /api), defina ex: root_path="/api"
    # para /docs e /redoc carregarem o openapi.json no caminho correto
    root_path: str = ""

    # Produção: hosts permitidos no header Host (ex.: api.tubequant.com,localhost para health interno).
    # Vazio = middleware desligado. Ver TrustedHostMiddleware no Starlette.
    trusted_hosts: str = ""
    # Cabeçalhos X-Content-Type-Options, X-Frame-Options, Referrer-Policy nas respostas.
    enable_security_headers: bool = True
    # Em produção costuma ser false atrás de gateway ou para não expor superfície de ataque.
    expose_api_docs: bool = True

    # Feature Flags para Starter AI
    enable_starter_ai: bool = True
    enable_llm_assist: bool = False
    enable_redis_cache: bool = False
    enable_trends_scraping: bool = True

    # Encryption key for API keys (Fernet)
    encryption_key: str = ""

    # Proxies HTTPS para pytrends (Motor A) — evita rate limit 429 do Google Trends
    # Formato: https://user:pass@ip1:port,https://user:pass@ip2:port
    # Deixar vazio para rodar sem proxy (sujeito a 429 em uso intenso)
    trends_proxies: str = ""

    # Stripe (checkout e webhooks)
    stripe_secret_key: str = ""
    stripe_webhook_secret: str = ""

    # Nano Banana (geração de imagem via Gemini) — https://nanobananaapi.dev
    nano_banana_api_key: str = ""

    # Suno (Music / Suno Master Studio) — docs.sunoapi.org
    suno_api_key: str = ""
    # Callback URL obrigatório na API Suno; use polling via get_record_info se não tiver webhook
    suno_callback_url: str = "https://example.com/suno-callback"

    # Cloudflare Image Worker (opcional) — geração de imagens via Workers AI (~100k/dia free)
    # workers/cloudflare-image no repo; deploy com wrangler; ref: github.com/syednomishah/cloudflare-image-worker
    cloudflare_image_worker_url: str = ""
    cloudflare_image_worker_api_key: str = ""

    # Storage de imagens geradas (thumb e cenas).
    # Opção 1 (R2): Cloudflare R2 — R2 → Manage R2 API Tokens → Create token.
    r2_account_id: str = ""
    r2_access_key_id: str = ""
    r2_secret_access_key: str = ""
    r2_bucket_name: str = ""
    # Opção 2 (filesystem): diretório local se R2 não configurado.
    generated_images_storage_path: str = ""
    generated_videos_storage_path: str = ""
    # Com R2: após upload da narração, apaga o MP3 de storage/audio (default). True = duplicar no disco.
    narration_keep_local_after_r2_upload: bool = False

    # Meta AI via Playwright (opcional, desacoplado). Ver docs/META_AI_PLAYWRIGHT_PROVIDER.md
    meta_ai_playwright_enabled: bool = False
    meta_ai_storage_state_path: str = ""
    meta_ai_headless: bool = True
    meta_ai_base_url: str = "https://www.meta.ai/create"
    # Worker Celery dedicado (fila separada do video_worker). Ver app/integrations/meta_ai_playwright/celery_worker.py
    meta_ai_celery_queue: str = "meta_ai"
    meta_ai_image_soft_time_limit_seconds: int = 660
    meta_ai_image_time_limit_seconds: int = 780
    meta_ai_video_soft_time_limit_seconds: int = 1260
    meta_ai_video_time_limit_seconds: int = 1380
    # Cena completa (imagem + vídeo na mesma sessão Playwright); deve ser ≥ imagem + vídeo.
    meta_ai_scene_soft_time_limit_seconds: int = 1860
    meta_ai_scene_time_limit_seconds: int = 2100
    # Anexado ao prompt só em geração de **imagem** (opcional). A Meta UI costuma devolver 4 miniaturas;
    # por defeito vazio — use só se quiser texto extra (ex. restrições). Não afecta vídeo.
    meta_ai_image_single_suffix: str = ""
    # Kit: tarefa ``pending`` sem worker a consumir — marcar falha após N s (evita 409 eterno).
    meta_ai_kit_stale_pending_seconds: int = 600
    # ``processing`` sem conclusão (worker morto). 0 = meta_ai_video_time_limit_seconds + 600.
    meta_ai_kit_stale_processing_seconds: int = 0

    # Celery: geração de vídeo a partir de JSON (MoviePy/ffmpeg). Vídeos longos + CPU fraca podem passar de 1h.
    # Soft = aviso SIGUSR1 / SoftTimeLimitExceeded; hard = kill do worker (deve ser > soft).
    video_generation_soft_time_limit_seconds: int = 7200  # 2h
    video_generation_time_limit_seconds: int = 8100  # 2h15 hard

    # Render: local | local_stock (Celery + clipes Pexels/Pixabay) | runpod_serverless | runpod_pod
    video_render_strategy: str = "local"
    # False = não gera .srt nem queima legendas (pula Whisper/heurística; render mais rápido). Admin pode sobrescrever na BD.
    video_embed_subtitles: bool = True
    # URL pública da API (sem barra final), ex.: https://api.seudominio.com — usada para montar o webhook do RunPod
    api_public_base_url: str = ""
    # RunPod — https://docs.runpod.io/
    runpod_api_key: str = ""
    runpod_serverless_endpoint_id: str = ""
    runpod_rest_base_url: str = "https://rest.runpod.io/v1"
    runpod_serverless_api_base_url: str = "https://api.runpod.ai/v2"
    # Pod on-demand: template no console RunPod; porta HTTP do worker (proxy https://{pod_id}-{port}.proxy.runpod.net)
    runpod_pod_template_id: str = ""
    runpod_pod_http_port: int = 8000
    runpod_pod_render_path: str = "/render"
    runpod_pod_poll_interval_seconds: float = 3.0
    runpod_pod_startup_timeout_seconds: int = 600
    # Segredo para webhook (query ?token= ou header X-TubeQuant-Webhook-Token). Se vazio, o webhook aceita sem token (apenas dev)
    video_runpod_webhook_secret: str = ""

    # RunPod Serverless — texto (BYOK: provider_id=runpod, API key = chave RunPod)
    # Endpoints públicos de template no hub (ajuste se o seu ID no console for outro).
    runpod_script_qwen_endpoint_id: str = "qwen3-32b-awq"
    runpod_script_granite_endpoint_id: str = "granite-4-0-h-small"
    runpod_script_dual_pass: bool = True
    runpod_script_use_runsync: bool = True
    runpod_script_runsync_wait_ms: int = 300000
    runpod_script_http_timeout_seconds: float = 360.0
    runpod_script_qwen_top_p: float = 0.85
    runpod_script_qwen_top_k: int = -1
    runpod_script_granite_temperature: float = 0.1
    runpod_script_granite_top_p: float = 0.9
    runpod_script_poll_interval_seconds: float = 1.5
    runpod_script_poll_timeout_seconds: float = 360.0

    # Shadow asset scraper (B-roll sem API, ex. Mixkit) — rotas admin; default desligado
    feature_scraper_broll: bool = False
    asset_scraper_http_timeout_seconds: float = 30.0
    asset_scraper_user_agent: str = "TubeQuant-AssetScraper/1.0"

    @property
    def trusted_hosts_list(self) -> list[str]:
        raw = (self.trusted_hosts or "").strip()
        if not raw:
            return []
        return [h.strip() for h in raw.split(",") if h.strip()]

    @property
    def cors_origins_list(self) -> list[str]:
        if isinstance(self.cors_origins, str):
            origins = [o.strip() for o in self.cors_origins.split(",") if o.strip()]
        else:
            origins = list(self.cors_origins) if self.cors_origins else ["http://localhost:3000", "http://localhost:3001", "http://127.0.0.1:3000", "http://127.0.0.1:3001"]
        extra = (self.frontend_origin or "").strip()
        if extra and extra not in origins:
            origins.append(extra)
        return origins

    class Config:
        env_file = ".env"
        case_sensitive = False
        extra = "ignore"


settings = Settings()
