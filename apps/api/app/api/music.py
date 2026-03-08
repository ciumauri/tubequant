"""
API endpoints para TubeQuant Music — Suno Master Studio.
Geração de prompt técnico e integração Suno (create task + polling).
"""
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.models.user import User
from app.music.domain import StyleConfig, build_suno_prompt
from app.music.application.use_cases import GenerateAudioPromptUseCase, GenerateMusicKitUseCase
from app.music.infrastructure.suno_client import SunoClient, SunoAPIError
from app.music.infrastructure.kit_zip import build_kit_zip


router = APIRouter(prefix="/api/music", tags=["music"])


class GenerateAudioPromptRequest(BaseModel):
    """Body para gerar prompt técnico Suno v4."""
    genre_base: str = Field(..., min_length=1, description="Gênero principal (ex.: Lofi Hip Hop, Synthwave)")
    energy: int = Field(50, ge=0, le=100, description="Energia do canal, 0-100")
    nostalgia: int = Field(30, ge=0, le=100, description="Nostalgia / vibe retrô, 0-100")
    era: Optional[str] = Field(None, description="Época (ex.: 1980s Neon Synth, 2026 Modern Crisp)")
    genre_fusion: Optional[str] = Field(None, description="Segundo gênero para fusão (ex.: Trap)")
    instrumental: bool = Field(True, description="Se True, prompt para mix instrumental (no vocals)")


@router.post("/generate-audio-prompt")
def generate_audio_prompt(
    body: GenerateAudioPromptRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Gera o prompt técnico para a API Suno v4 a partir da configuração de estilo.
    Aplica camadas de fidelidade, espacialidade (por gênero), energia/nostalgia e era.
    """
    try:
        config = StyleConfig(
            genre_base=body.genre_base,
            energy=body.energy,
            nostalgia=body.nostalgia,
            era=body.era,
            genre_fusion=body.genre_fusion,
            instrumental=body.instrumental,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    use_case = GenerateAudioPromptUseCase()
    result = use_case.execute(config)
    return result


class GenerateMusicRequest(BaseModel):
    """Body para gerar música via Suno (1 tarefa = 2 faixas)."""
    prompt: Optional[str] = Field(None, description="Prompt técnico pronto. Se omitido, usa genre_base + energy/nostalgia para montar.")
    genre_base: Optional[str] = Field(None, description="Gênero (usado se prompt omitido)")
    energy: int = Field(50, ge=0, le=100)
    nostalgia: int = Field(30, ge=0, le=100)
    era: Optional[str] = None
    genre_fusion: Optional[str] = None
    instrumental: bool = True
    title: str = Field("TubeQuant Track", max_length=80)
    model: str = Field("V4", description="V4, V4_5, V4_5PLUS, V4_5ALL, V5")
    wait: bool = Field(False, description="Se True, aguarda conclusão e retorna tracks (polling até ~5 min)")


@router.post("/generate")
def generate_music(
    body: GenerateMusicRequest,
    current_user: User = Depends(get_current_user),
):
    """
    Cria tarefa de geração na API Suno (2 faixas por request).
    Com wait=true, faz polling até concluir e retorna as URLs de áudio e capa.
    Requer SUNO_API_KEY configurada.
    """
    if not (settings.suno_api_key or "").strip():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Suno não configurado. Defina SUNO_API_KEY no servidor.",
        )
    if body.prompt and body.prompt.strip():
        prompt = body.prompt.strip()
    else:
        if not (body.genre_base or "").strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Informe prompt ou genre_base para gerar o estilo.",
            )
        try:
            config = StyleConfig(
                genre_base=body.genre_base or "",
                energy=body.energy,
                nostalgia=body.nostalgia,
                era=body.era,
                genre_fusion=body.genre_fusion,
                instrumental=body.instrumental,
            )
        except ValueError as e:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
        prompt = build_suno_prompt(config)
    client = SunoClient(
        api_key=settings.suno_api_key,
        callback_url=settings.suno_callback_url or "https://example.com/suno-callback",
    )
    try:
        task_id = client.create_task(
            prompt=prompt,
            instrumental=body.instrumental,
            model=body.model,
            title=(body.title or "TubeQuant Track").strip()[:80],
        )
    except SunoAPIError as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY if "conectar" in str(e).lower() else status.HTTP_400_BAD_REQUEST,
            detail=e.detail or str(e),
        )
    if not body.wait:
        return {"task_id": task_id, "message": "Tarefa criada. Use GET /api/music/generate/record-info?taskId=... para consultar o status."}
    try:
        info = client.wait_for_completion(task_id, max_wait_seconds=300, poll_interval=10)
    except SunoAPIError as e:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=e.detail or str(e))
    return {"task_id": task_id, "status": info.get("status"), "tracks": info.get("suno_data", [])}


@router.get("/generate/record-info")
def get_generate_record_info(
    taskId: str,
    current_user: User = Depends(get_current_user),
):
    """
    Consulta status e resultado de uma tarefa Suno (polling).
    Retorna status (PENDING, SUCCESS, ...) e tracks quando SUCCESS.
    """
    if not (settings.suno_api_key or "").strip():
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="SUNO_API_KEY não configurada.")
    client = SunoClient(api_key=settings.suno_api_key, callback_url=settings.suno_callback_url or "")
    try:
        info = client.get_record_info(taskId)
    except SunoAPIError as e:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=e.detail or str(e))
    return {"task_id": info.get("task_id"), "status": info.get("status"), "tracks": info.get("suno_data", [])}


class GenerateMusicKitRequest(BaseModel):
    """Body para gerar kit completo: batch de faixas + YOUTUBE_READY.txt + SEO.txt."""
    genre_base: str = Field(..., min_length=1, description="Gênero principal (ex.: Lofi Hip Hop, Funk)")
    energy: int = Field(50, ge=0, le=100)
    nostalgia: int = Field(30, ge=0, le=100)
    era: Optional[str] = None
    genre_fusion: Optional[str] = None
    instrumental: bool = True
    num_tracks: int = Field(5, ge=1, le=10, description="Quantidade de faixas (cada tarefa Suno = 2 faixas)")
    album_title: str = Field("Mix 2026", max_length=80)
    model: str = Field("V4", description="V4, V4_5, V4_5PLUS, V4_5ALL, V5")


@router.post("/generate-music-kit")
def generate_music_kit(
    body: GenerateMusicKitRequest,
    current_user: User = Depends(get_current_user),
):
    """
    Gera kit de canal de música: N faixas via Suno (batch), descrição viral (YOUTUBE_READY.txt)
    e SEO.txt. Pode levar vários minutos (polling de múltiplas tarefas Suno).
    """
    if not (settings.suno_api_key or "").strip():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Suno não configurado. Defina SUNO_API_KEY no servidor.",
        )
    try:
        config = StyleConfig(
            genre_base=body.genre_base,
            energy=body.energy,
            nostalgia=body.nostalgia,
            era=body.era,
            genre_fusion=body.genre_fusion,
            instrumental=body.instrumental,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    use_case = GenerateMusicKitUseCase()
    try:
        result = use_case.execute(
            config,
            num_tracks=body.num_tracks,
            album_title=(body.album_title or "Mix 2026").strip()[:80],
            model=body.model,
        )
    except SunoAPIError as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY if "conectar" in str(e).lower() else status.HTTP_400_BAD_REQUEST,
            detail=e.detail or str(e),
        )
    return result


class BuildKitZipRequest(BaseModel):
    """Body para montar e baixar o ZIP do kit (MP3s + SEO.txt + YOUTUBE_READY.txt)."""
    tracks: list[dict[str, Any]] = Field(..., description="Lista de faixas com audio_url e opcionalmente title")
    youtube_ready_txt: str = Field("", description="Conteúdo do YOUTUBE_READY.txt")
    seo_txt: str = Field("", description="Conteúdo do SEO.txt")
    album_title: str = Field("Mix 2026", max_length=80, description="Nome do álbum (usado no nome do arquivo ZIP)")


@router.post("/build-kit-zip")
def build_kit_zip_endpoint(
    body: BuildKitZipRequest,
    current_user: User = Depends(get_current_user),
):
    """
    Monta um ZIP com as faixas (baixadas das URLs), YOUTUBE_READY.txt e SEO.txt.
    Retorna application/zip para download. Pode levar alguns segundos se houver muitas faixas.
    """
    try:
        zip_bytes = build_kit_zip(
            tracks=body.tracks,
            youtube_ready_txt=body.youtube_ready_txt,
            seo_txt=body.seo_txt,
            album_title=(body.album_title or "Mix 2026").strip()[:80],
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Erro ao montar o ZIP: {e!s}",
        )
    filename = "kit_producao.zip"
    if body.album_title and body.album_title.strip():
        safe = "".join(c for c in body.album_title.strip()[:50] if c.isalnum() or c in " _-")
        if safe:
            filename = f"{safe}.zip"
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
