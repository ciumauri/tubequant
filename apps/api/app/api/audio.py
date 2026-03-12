"""
API endpoints para geração de áudio (TTS).
ElevenLabs, AWS Polly, Noiz.ai, MeloTTS — BYOK.
Múltiplas configs por provedor (várias chaves).
"""
import logging
import os
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.models.user import User
from app.services.audio_config_service import AudioConfigService, AUDIO_PROVIDERS
from app.audio.application.use_cases import GenerateNarrationUseCase
from app.audio.domain import AudioProviderError

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/audio", tags=["audio"])


def get_audio_config_service(db: Session = Depends(get_db)) -> AudioConfigService:
    """Dependency para obter serviço de config de áudio."""
    key = settings.encryption_key or "default-encryption-key-change-in-production"
    return AudioConfigService(db, key)


class GenerateNarrationRequest(BaseModel):
    """Request para geração de narração."""
    text: str = Field(..., min_length=1, description="Texto/roteiro a ser narrado")
    project_id: Optional[str] = Field(None, description="ID do projeto para organizar no storage")
    config_id: Optional[str] = Field(None, description="ID da config de áudio. Se omitido, usa a primária.")


class GenerateNarrationResponse(BaseModel):
    """Response da geração de narração."""
    file_path: str = Field(..., description="Path relativo do arquivo (ex.: storage/audio/narration_xxx.mp3)")
    download_url: str = Field(..., description="URL para download: GET /api/audio/download/{path}")
    provider: str = Field(..., description="Provedor usado (elevenlabs, aws_polly, etc.)")


def _get_use_case() -> GenerateNarrationUseCase:
    """Factory do use case."""
    return GenerateNarrationUseCase()


@router.get("/providers")
def list_providers():
    """
    Lista provedores de áudio disponíveis.
    """
    return {
        "providers": [
            {"id": "elevenlabs", "name": "ElevenLabs", "docs": "https://elevenlabs.io/docs"},
            {"id": "aws_polly", "name": "AWS Polly", "docs": "https://docs.aws.amazon.com/polly/"},
            {"id": "noiz_ai", "name": "Noiz.ai", "docs": "https://docs.noiz.ai"},
            {"id": "melo_tts", "name": "MeloTTS", "docs": "https://github.com/myshell-ai/MeloTTS"},
        ]
    }


# ---------------------------------------------------------------------------
# CRUD de configs de áudio (múltiplas por provedor)
# ---------------------------------------------------------------------------

class AudioConfigResponse(BaseModel):
    id: str
    provider_id: str
    display_name: str
    voice_id: Optional[str] = None
    voice_settings: Dict[str, Any] = Field(default_factory=dict)
    custom_settings: Dict[str, Any] = Field(default_factory=dict)
    last_used_at: Optional[str] = None
    created_at: Optional[str] = None
    is_enabled: bool = True
    is_primary: bool = False


class AudioConfigCreate(BaseModel):
    provider_id: str = Field(..., description="elevenlabs, aws_polly, noiz_ai, melo_tts")
    display_name: Optional[str] = None
    credentials: Dict[str, Any] = Field(..., description="api_key, access_key/secret_key, api_url, etc.")
    voice_id: Optional[str] = None
    voice_settings: Optional[Dict[str, Any]] = None


class AudioConfigUpdate(BaseModel):
    display_name: Optional[str] = None
    credentials: Optional[Dict[str, Any]] = None
    voice_id: Optional[str] = None
    voice_settings: Optional[Dict[str, Any]] = None


class AudioConfigWithCredentialsResponse(AudioConfigResponse):
    credentials: Dict[str, Any] = Field(default_factory=dict)


@router.get("/configs", response_model=List[AudioConfigResponse])
def get_audio_configs(
    current_user: User = Depends(get_current_user),
    audio_svc: AudioConfigService = Depends(get_audio_config_service),
):
    """Lista configs de áudio do usuário."""
    configs = audio_svc.get_user_audio_configs(str(current_user.id))
    return [
        AudioConfigResponse(
            id=c["id"],
            provider_id=c["provider_id"],
            display_name=c["display_name"],
            voice_id=c.get("voice_id"),
            voice_settings=c.get("voice_settings") or {},
            custom_settings=c.get("custom_settings") or {},
            last_used_at=str(c["last_used_at"]) if c.get("last_used_at") else None,
            created_at=str(c["created_at"]) if c.get("created_at") else None,
            is_enabled=c.get("is_enabled", True),
            is_primary=c.get("is_primary", False),
        )
        for c in configs
    ]


@router.post("/configs", response_model=AudioConfigResponse)
def create_audio_config(
    data: AudioConfigCreate,
    current_user: User = Depends(get_current_user),
    audio_svc: AudioConfigService = Depends(get_audio_config_service),
):
    """Cria nova config de áudio."""
    provider_id = (data.provider_id or "").strip().lower()
    if provider_id not in AUDIO_PROVIDERS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Provedor inválido. Use: {', '.join(AUDIO_PROVIDERS)}",
        )
    config = audio_svc.save_user_audio_config(
        user_id=str(current_user.id),
        provider_id=provider_id,
        credentials=data.credentials,
        display_name=data.display_name,
        voice_id=data.voice_id,
        voice_settings=data.voice_settings,
    )
    return AudioConfigResponse(
        id=str(config.id),
        provider_id=config.provider_id,
        display_name=config.display_name or AUDIO_PROVIDERS.get(config.provider_id, {}).get("display_name", config.provider_id),
        voice_id=config.voice_id,
        voice_settings=config.voice_settings or {},
        custom_settings=config.custom_settings or {},
        last_used_at=str(config.last_used_at) if config.last_used_at else None,
        created_at=str(config.created_at) if config.created_at else None,
        is_enabled=True,
        is_primary=False,
    )


@router.put("/configs/{config_id}", response_model=AudioConfigResponse)
def update_audio_config(
    config_id: str,
    data: AudioConfigUpdate,
    current_user: User = Depends(get_current_user),
    audio_svc: AudioConfigService = Depends(get_audio_config_service),
):
    """Atualiza config de áudio. Credenciais opcionais (se omitidas, mantém as atuais)."""
    try:
        config = audio_svc.save_user_audio_config(
            user_id=str(current_user.id),
            provider_id="",
            credentials=data.credentials or {},
            display_name=data.display_name,
            voice_id=data.voice_id,
            voice_settings=data.voice_settings,
            config_id=config_id,
            update_credentials=bool(data.credentials),
        )
    except ValueError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Config não encontrada")
    settings = config.custom_settings or {}
    return AudioConfigResponse(
        id=str(config.id),
        provider_id=config.provider_id,
        display_name=config.display_name or "",
        voice_id=config.voice_id,
        voice_settings=config.voice_settings or {},
        custom_settings={k: v for k, v in settings.items() if not k.startswith("_")},
        last_used_at=str(config.last_used_at) if config.last_used_at else None,
        created_at=str(config.created_at) if config.created_at else None,
        is_enabled=settings.get("_enabled", True),
        is_primary=settings.get("_primary", False),
    )


@router.get("/configs/{config_id}/credentials", response_model=AudioConfigWithCredentialsResponse)
def get_audio_config_credentials(
    config_id: str,
    current_user: User = Depends(get_current_user),
    audio_svc: AudioConfigService = Depends(get_audio_config_service),
):
    """Retorna config com credenciais (para edição)."""
    configs = audio_svc.get_user_audio_configs(str(current_user.id))
    cfg = next((c for c in configs if c["id"] == config_id), None)
    if not cfg:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Config não encontrada")
    provider_id, credentials, _ = audio_svc.get_user_audio_credentials(
        str(current_user.id), config_id
    )
    return AudioConfigWithCredentialsResponse(
        id=cfg["id"],
        provider_id=cfg["provider_id"],
        display_name=cfg["display_name"],
        voice_id=cfg.get("voice_id"),
        voice_settings=cfg.get("voice_settings") or {},
        custom_settings=cfg.get("custom_settings") or {},
        last_used_at=cfg.get("last_used_at"),
        created_at=str(cfg["created_at"]) if cfg.get("created_at") else None,
        is_enabled=cfg.get("is_enabled", True),
        is_primary=cfg.get("is_primary", False),
        credentials=credentials,
    )


@router.delete("/configs/{config_id}")
def delete_audio_config(
    config_id: str,
    current_user: User = Depends(get_current_user),
    audio_svc: AudioConfigService = Depends(get_audio_config_service),
):
    """Remove config de áudio."""
    ok = audio_svc.delete_user_audio_config(str(current_user.id), config_id)
    if not ok:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Config não encontrada")
    return {"message": "Config removida com sucesso"}


@router.patch("/configs/{config_id}/toggle")
def toggle_audio_config(
    config_id: str,
    current_user: User = Depends(get_current_user),
    audio_svc: AudioConfigService = Depends(get_audio_config_service),
):
    """Ativa/desativa config."""
    try:
        return audio_svc.toggle_user_audio_config(str(current_user.id), config_id)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Config não encontrada")


@router.patch("/configs/{config_id}/set-primary")
def set_primary_audio_config(
    config_id: str,
    current_user: User = Depends(get_current_user),
    audio_svc: AudioConfigService = Depends(get_audio_config_service),
):
    """Define config como primária."""
    try:
        return audio_svc.set_primary_user_audio_config(str(current_user.id), config_id)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Config não encontrada")


@router.post("/generate-narration", response_model=GenerateNarrationResponse)
def generate_narration(
    request: GenerateNarrationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    audio_svc: AudioConfigService = Depends(get_audio_config_service),
):
    """
    Gera narração (TTS) a partir do texto usando a config de áudio do usuário.
    Use config_id para escolher qual config usar; se omitido, usa a primária.
    """
    config_id = request.config_id or audio_svc.get_primary_config_id(str(current_user.id))
    if not config_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Configure o áudio em Configurações de Áudio: "
                "adicione pelo menos uma config (ElevenLabs, AWS Polly, Noiz.ai ou MeloTTS) "
                "e cadastre suas API keys."
            ),
        )

    try:
        provider, credentials, settings = audio_svc.get_user_audio_credentials(
            str(current_user.id), config_id
        )
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Config de áudio não encontrada.",
        )

    use_case = _get_use_case()
    try:
        file_path = use_case.execute(
            provider_name=provider,
            text=request.text,
            credentials=credentials,
            settings=settings,
            project_id=request.project_id,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except AudioProviderError as e:
        # 400 para chave inválida (evita confusão com JWT 401), 429 para rate limit
        code = status.HTTP_400_BAD_REQUEST if e.status_code == 401 else status.HTTP_502_BAD_GATEWAY
        if e.status_code == 429:
            code = status.HTTP_429_TOO_MANY_REQUESTS
        raise HTTPException(status_code=code, detail=e.message)

    audio_svc.mark_last_used(str(current_user.id), config_id)

    base_dir = os.path.abspath("storage/audio")
    if file_path.startswith(base_dir):
        rel_path = os.path.relpath(file_path, base_dir)
    else:
        rel_path = os.path.basename(file_path)
    rel_path = rel_path.replace(os.sep, "/")
    download_url = f"/api/audio/download/{rel_path}"

    return GenerateNarrationResponse(
        file_path=rel_path,
        download_url=download_url,
        provider=provider,
    )


@router.get("/download/{file_path:path}")
def download_audio(
    file_path: str,
    current_user: User = Depends(get_current_user),
):
    """
    Download do arquivo de áudio gerado.
    O file_path deve ser o path relativo retornado por generate-narration.
    Por segurança, só permite download de arquivos em storage/audio/.
    """
    if ".." in file_path or file_path.startswith("/"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Path inválido")
    full_path = os.path.abspath(os.path.normpath(os.path.join("storage/audio", file_path)))
    base_dir = os.path.abspath("storage/audio")
    if not full_path.startswith(base_dir):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Path inválido")
    if not os.path.isfile(full_path):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Arquivo não encontrado")
    return FileResponse(full_path, media_type="audio/mpeg", filename=os.path.basename(full_path))
