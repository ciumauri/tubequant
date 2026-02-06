"""
TubeQuant API - Monitoramento estratégico de YouTube (VPH e outliers).
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.database import engine, Base
from app.models import User  # noqa: F401 - registra tabela no Base
from app.api import auth, google_oauth

app = FastAPI(
    title="TubeQuant API",
    description="API para monitoramento de canais YouTube — VPH e outliers",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(google_oauth.router)


@app.on_event("startup")
def create_tables():
    Base.metadata.create_all(bind=engine)


@app.get("/")
def root():
    return {"message": "TubeQuant API"}


@app.get("/health")
def health():
    return {"status": "ok"}
