"""
API endpoints para configuração de dados híbridos.
Gerencia configurações de fontes de dados (YouTube API, yt-dlp, Playwright).
"""
from fastapi import APIRouter, HTTPException, status, BackgroundTasks, Depends
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field
from typing import Dict, Any, Optional
import logging

from app.core.database import get_db
from app.models.user import User
from app.api.dependencies import get_current_user
from app.services.hybrid_data_service import HybridDataService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/hybrid-config", tags=["hybrid-config"])


class YouTubeAPIConfig(BaseModel):
    enabled: bool = False
    api_key: Optional[str] = None
    quota_limit: int = 10000
    priority: int = 1


class YTDLPConfig(BaseModel):
    enabled: bool = False
    use_proxy: bool = False
    priority: int = 2


class PlaywrightConfig(BaseModel):
    enabled: bool = False
    use_proxy: bool = False
    priority: int = 3


class SunoAPIConfig(BaseModel):
    enabled: bool = False
    api_key: Optional[str] = None


class AudioAPIConfig(BaseModel):
    """Configuração de áudio TTS (ElevenLabs, AWS Polly, Noiz.ai, Kokoro local)."""
    enabled: bool = False
    provider: Optional[str] = None  # elevenlabs | aws_polly | noiz_ai | kokoro
    voice_id: Optional[str] = None
    voice_settings: Optional[Dict[str, Any]] = None
    provider_config: Optional[Dict[str, Dict[str, Any]]] = None


class HybridConfigRequest(BaseModel):
    youtube_api: YouTubeAPIConfig = YouTubeAPIConfig()
    ytdlp: YTDLPConfig = YTDLPConfig()
    playwright: PlaywrightConfig = PlaywrightConfig()
    suno_api: SunoAPIConfig = SunoAPIConfig()
    audio_api: Optional[AudioAPIConfig] = None


class SourceTestResponse(BaseModel):
    status: str  # "success", "error", "testing"
    message: str
    details: Optional[Dict[str, Any]] = None


def get_hybrid_service(db: Session, user: User) -> HybridDataService:
    """Cria instância do serviço com configurações do usuário."""
    return HybridDataService(db, user.id)


@router.get("/config", response_model=HybridConfigRequest)
def get_config(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Busca configuração atual de dados híbridos."""
    try:
        service = get_hybrid_service(db, current_user)
        config = service.get_config()
        if "suno_api" not in config:
            config["suno_api"] = {"enabled": False, "api_key": None}
        if "audio_api" not in config:
            config["audio_api"] = {"enabled": False, "provider": None, "provider_config": {}}
        return config
    except Exception as e:
        logger.error(f"Erro ao buscar configuração: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Erro ao carregar configuração"
        )


@router.post("/config")
def save_config(
    config: HybridConfigRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Salva configuração de dados híbridos."""
    try:
        config_dict = config.model_dump(exclude_none=True)
        if config.audio_api is not None:
            config_dict["audio_api"] = config.audio_api.model_dump(exclude_none=True)
        # Merge com config existente para não perder seções não enviadas (ex.: audio_api)
        service = get_hybrid_service(db, current_user)
        existing = service.get_config()
        config_dict = {**existing, **config_dict}
        logger.info(f"Configuração recebida para salvar: {config_dict}")
        logger.info(f"API key do YouTube: {repr(config.youtube_api.api_key)}")
        logger.info(f"Prioridades: YouTube={config.youtube_api.priority}, yt-dlp={config.ytdlp.priority}, Playwright={config.playwright.priority}")
        
        # Validar API key do YouTube se estiver habilitada
        if config.youtube_api.enabled and not config.youtube_api.api_key:
            logger.error("YouTube API habilitado mas sem API key")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="API key do YouTube é obrigatória quando a fonte está habilitada"
            )
        
        if config.youtube_api.api_key and len(config.youtube_api.api_key) < 10:
            logger.error(f"API key muito curta: {len(config.youtube_api.api_key)} caracteres")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="API key do YouTube é muito curta ou inválida"
            )
        if config.suno_api.enabled and (not config.suno_api.api_key or len((config.suno_api.api_key or "").strip()) < 10):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Chave da API Suno é obrigatória e deve ter pelo menos 10 caracteres quando Suno está habilitado"
            )
        service = get_hybrid_service(db, current_user)
        result = service.save_config(config_dict)
        logger.info(f"Resultado do salvamento: {result}")
        return {"success": True, "message": "Configuração salva com sucesso"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Erro ao salvar configuração: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Erro ao salvar configuração"
        )


@router.post("/test/{source}", response_model=SourceTestResponse)
async def test_source(
    source: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Testa uma fonte de dados específica."""
    if source not in ["youtube_api", "ytdlp", "playwright"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Fonte de dados inválida"
        )
    
    try:
        logger.info(f"Testing source {source} for user {current_user.id}")
        service = get_hybrid_service(db, current_user)
        result = await service.test_source(source)
        logger.info(f"Test result for {source}: {result}")
        return result
    except ValueError as e:
        # Erros de validação (API key inválida, etc.)
        logger.warning(f"Erro de validação ao testar fonte {source}: {e}")
        return SourceTestResponse(
            status="error",
            message=str(e)
        )
    except Exception as e:
        logger.error(f"Erro ao testar fonte {source}: {e}")
        return SourceTestResponse(
            status="error",
            message=f"Erro ao testar {source}: {str(e)}"
        )


@router.get("/status")
async def get_sources_status(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Busca status de todas as fontes de dados."""
    try:
        service = get_hybrid_service(db, current_user)
        status = await service.get_sources_status()
        return status
    except Exception as e:
        logger.error(f"Erro ao buscar status: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Erro ao carregar status das fontes"
        )
