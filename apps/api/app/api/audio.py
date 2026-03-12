"""
API endpoints para geração de áudio (TTS).
ElevenLabs, AWS Polly, Noiz.ai, MeloTTS — BYOK.
"""
import logging
import os
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.api.dependencies import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.utils.youtube_api import get_user_audio_config
from app.audio.application.use_cases import GenerateNarrationUseCase
from app.audio.domain import AudioProviderError

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/audio", tags=["audio"])


class GenerateNarrationRequest(BaseModel):
    """Request para geração de narração."""
    text: str = Field(..., min_length=1, description="Texto/roteiro a ser narrado")
    project_id: Optional[str] = Field(None, description="ID do projeto para organizar no storage")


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


@router.post("/generate-narration", response_model=GenerateNarrationResponse)
def generate_narration(
    request: GenerateNarrationRequest,
    current_user: User = Depends(get_current_user),
    db=Depends(get_db),
):
    """
    Gera narração (TTS) a partir do texto usando o provider configurado pelo usuário.
    Requer configuração em Configuração de Dados Híbridos (audio_api).
    """
    audio_config = get_user_audio_config(db, current_user)
    if not audio_config:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Configure o áudio em Configuração de Dados Híbridos: "
                "ative audio_api, escolha o provedor (ElevenLabs, AWS Polly, Noiz.ai ou MeloTTS) "
                "e cadastre suas API keys."
            ),
        )

    provider = audio_config["provider"]
    credentials = audio_config["credentials"]
    voice_id = audio_config.get("voice_id")
    voice_settings = audio_config.get("voice_settings") or {}

    settings = {"voice_id": voice_id, **voice_settings}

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
        code = status.HTTP_502_BAD_GATEWAY
        if e.status_code == 401:
            code = status.HTTP_401_UNAUTHORIZED
        elif e.status_code == 429:
            code = status.HTTP_429_TOO_MANY_REQUESTS
        raise HTTPException(status_code=code, detail=e.message)

    # Path relativo para o frontend (para download)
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
