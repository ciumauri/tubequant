"""
TubeQuant API - Monitoramento estratégico de YouTube (VPH e outliers).
"""

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.docs import get_redoc_html, get_swagger_ui_html
from fastapi.responses import JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.core.config import settings
from app.core.production_validation import validate_production_settings
from app.middleware.security_headers import SecurityHeadersMiddleware
from app.core.database import SessionLocal
from app.shared.exceptions import (
    ServiceUnavailableError,
    DomainException,
    ResourceNotFoundError,
    AccessDeniedError,
    ValidationError,
    NotEligibleError,
)
from app.api import (
    admin,
    admin_asset_scraper,
    admin_scraper,
    audio,
    auth,
    billing,
    cache,
    channels,
    dashboard,
    discovery,
    earnings,
    google_custom_search,
    google_oauth,
    hybrid_config,
    infrastructure,
    llm,
    meta_ai_kit,
    music,
    niches,
    script_modeling,
    sidebar_modules,
    starter,
    thumbnail,
    video,
)
from app.api.webhooks import runpod_video as webhook_runpod_video
from app.api.webhooks import billing_payments as webhook_billing_payments
from app.services.generated_image_storage import log_generated_images_backend_on_startup
from app.api.v1 import scripts as scripts_v1, seo_extractor
from app.services.hybrid_llm_service import AllLLMProvidersFailedError

logger = logging.getLogger(__name__)
_root_path = (settings.root_path or "").strip() or ""

_openapi_url = "/openapi.json" if settings.expose_api_docs else None

app = FastAPI(
    title="TubeQuant API",
    description="API para monitoramento de canais YouTube — VPH e outliers",
    version="1.0.0",
    docs_url=None,
    redoc_url=None,
    openapi_url=_openapi_url,
    root_path=_root_path or None,
)

# Ordem: último add_middleware = mais externo (recebe o pedido primeiro).
# SecurityHeaders só altera a resposta; TrustedHost valida Host antes das rotas.
_origins = settings.cors_origins_list
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_origin_regex=r"https://.*\.trycloudflare\.com",
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["*"],
)
if settings.trusted_hosts_list:
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=settings.trusted_hosts_list,
    )
if settings.enable_security_headers:
    app.add_middleware(SecurityHeadersMiddleware)


def _domain_exception_handler(request, exc: DomainException) -> JSONResponse:
    """Traduz exceções de domínio para resposta HTTP."""
    if isinstance(exc, ResourceNotFoundError):
        status_code = 404
    elif isinstance(exc, AccessDeniedError):
        status_code = 403
    elif isinstance(exc, ServiceUnavailableError):
        status_code = 503
    elif isinstance(exc, (ValidationError, NotEligibleError)):
        status_code = 400
    else:
        status_code = 400
    return JSONResponse(
        status_code=status_code,
        content={"detail": exc.message or exc.code},
    )


app.add_exception_handler(ResourceNotFoundError, _domain_exception_handler)
app.add_exception_handler(AccessDeniedError, _domain_exception_handler)
app.add_exception_handler(ServiceUnavailableError, _domain_exception_handler)
app.add_exception_handler(ValidationError, _domain_exception_handler)
app.add_exception_handler(NotEligibleError, _domain_exception_handler)
app.add_exception_handler(DomainException, _domain_exception_handler)


def _all_llm_providers_failed_handler(request, exc: AllLLMProvidersFailedError) -> JSONResponse:
    """Evita 500 quando só há Groq e o RPD estourou, ou todos os BYOK falharam."""
    orig = exc.original
    err_s = str(orig).lower()

    # Cota diária free tier Gemini (RPD por modelo) — não é "tente de novo em 30s"
    is_gemini_free_tier_daily = any(
        m in err_s
        for m in (
            "generate_requests_per_day",
            "perdayperprojectpermodel",
            "generate_content_free_tier_requests",
        )
    )
    is_rate_limit = (
        not is_gemini_free_tier_daily
        and (
            "429" in err_s
            or "rate_limit" in err_s
            or "rate limit" in err_s
            or "too many requests" in err_s
        )
    )
    try:
        from openai import RateLimitError

        if isinstance(orig, RateLimitError) and not is_gemini_free_tier_daily:
            is_rate_limit = True
    except ImportError:
        pass

    if is_gemini_free_tier_daily:
        status_code = 503
        detail = (
            "A cota gratuita diária da API Google Gemini para este modelo foi atingida "
            "(ex.: limite de pedidos por dia no free tier do gemini-2.5-flash). "
            "Ative faturamento no projeto Google AI, use outra chave/projeto ou adicione um segundo "
            "provedor LLM (OpenAI, Groq, etc.) em Configurações. "
            "Documentação: https://ai.google.dev/gemini-api/docs/rate-limits — "
            "painel de uso: https://ai.dev/rate-limit"
        )
    elif is_rate_limit:
        status_code = 429
        detail = str(exc)
    else:
        status_code = 503
        detail = str(exc)

    return JSONResponse(
        status_code=status_code,
        content={
            "detail": detail,
            "code": (
                "llm_gemini_free_tier_daily"
                if is_gemini_free_tier_daily
                else "llm_all_providers_failed"
            ),
            "configs_tried": exc.configs_tried,
        },
    )


app.add_exception_handler(AllLLMProvidersFailedError, _all_llm_providers_failed_handler)

app.include_router(auth.router)
app.include_router(google_oauth.router)
app.include_router(google_custom_search.router)
app.include_router(channels.router)
app.include_router(dashboard.router)
app.include_router(niches.router)
app.include_router(discovery.router)
app.include_router(cache.router)
app.include_router(earnings.router)
app.include_router(infrastructure.router)
app.include_router(starter.router)
app.include_router(admin_scraper.router)
app.include_router(admin_asset_scraper.router)
app.include_router(admin.router)
app.include_router(sidebar_modules.router)
app.include_router(hybrid_config.router)
app.include_router(llm.router)
app.include_router(music.router)
app.include_router(audio.router)
app.include_router(billing.router)
app.include_router(thumbnail.router)
app.include_router(video.router)
app.include_router(meta_ai_kit.router)
app.include_router(webhook_runpod_video.router, prefix="/api/webhooks")
app.include_router(webhook_billing_payments.router, prefix="/api/webhooks")
app.include_router(script_modeling.router)
app.include_router(scripts_v1.router)
app.include_router(seo_extractor.router)


@app.on_event("startup")
def startup_import_starter_niches():
    """Validação de produção, logs de storage e seed Starter."""
    validate_production_settings()
    log_generated_images_backend_on_startup()
    try:
        from app.scripts.seed_starter_data import seed_niches_and_subniches
        db = SessionLocal()
        try:
            seed_niches_and_subniches(db)
            db.commit()
        finally:
            db.close()
    except Exception as e:
        logger.warning("Starter niches import on startup skipped: %s", e)

# Docs com versões fixas do ReDoc/Swagger para evitar CDN quebrado (redoc@next)
_OPENAPI_SPEC_URL = f"{_root_path.rstrip('/')}/openapi.json" if _root_path else "/openapi.json"
_REDOC_JS = "https://cdn.jsdelivr.net/npm/redoc@2.1.3/bundles/redoc.standalone.js"
_SWAGGER_JS = "https://cdn.jsdelivr.net/npm/swagger-ui-dist@5.9.0/swagger-ui-bundle.js"
_SWAGGER_CSS = "https://cdn.jsdelivr.net/npm/swagger-ui-dist@5.9.0/swagger-ui.css"

if settings.expose_api_docs:

    @app.get("/redoc", include_in_schema=False)
    def redoc_html():
        return get_redoc_html(
            openapi_url=_OPENAPI_SPEC_URL,
            title=f"{app.title} - ReDoc",
            redoc_js_url=_REDOC_JS,
            redoc_favicon_url="https://fastapi.tiangolo.com/img/favicon.png",
        )

    @app.get("/docs", include_in_schema=False)
    def swagger_html():
        return get_swagger_ui_html(
            openapi_url=_OPENAPI_SPEC_URL,
            title=f"{app.title} - Swagger",
            swagger_js_url=_SWAGGER_JS,
            swagger_css_url=_SWAGGER_CSS,
            swagger_favicon_url="https://fastapi.tiangolo.com/img/favicon.png",
        )


@app.get("/")
def root():
    return {"message": "TubeQuant API"}


def _health_payload():
    """Payload do health check para load balancer e monitoramento."""
    return {
        "status": "ok",
        "youtube_api_key_configured": bool((settings.youtube_api_key or "").strip()),
    }


@app.get("/health")
def health():
    """Status da API (variáveis sensíveis não expostas)."""
    return _health_payload()


@app.get("/api/health")
def api_health():
    """Alias de /health sob /api para LBs que esperam /api/health."""
    return _health_payload()
