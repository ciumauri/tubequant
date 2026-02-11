"""
TubeQuant API - Monitoramento estratégico de YouTube (VPH e outliers).
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.api import auth, google_oauth, channels, dashboard, niches, discovery, cache, earnings, infrastructure

app = FastAPI(
    title="TubeQuant API",
    description="API para monitoramento de canais YouTube — VPH e outliers",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["*"],
)

app.include_router(auth.router)
app.include_router(google_oauth.router)
app.include_router(channels.router)
app.include_router(dashboard.router)
app.include_router(niches.router)
app.include_router(discovery.router, prefix="/api")
app.include_router(cache.router)
app.include_router(earnings.router)
app.include_router(infrastructure.router)


@app.get("/")
def root():
    return {"message": "TubeQuant API"}


@app.get("/health")
def health():
    """Status da API e se variáveis sensíveis estão configuradas (sem expor valores)."""
    return {
        "status": "ok",
        "youtube_api_key_configured": bool((settings.youtube_api_key or "").strip()),
    }
