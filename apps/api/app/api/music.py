"""
API endpoints para TubeQuant Music — Suno Master Studio.
Geração de prompt técnico e integração Suno (create task + polling).
"""
import json
import logging
from typing import Any, Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.models.user import User
from app.utils.youtube_api import get_user_suno_api_key
from app.models.music_kit import MusicKit
from app.music.domain import StyleConfig, build_suno_prompt, get_remix_preset_tags
from app.music.application.use_cases import GenerateAudioPromptUseCase, GenerateMusicKitUseCase
from app.music.infrastructure.suno_client import SunoClient, SunoAPIError
from app.music.infrastructure.kit_zip import build_kit_zip


router = APIRouter(prefix="/api/music", tags=["music"])


def _suno_api_key(db: Session, user: User) -> str:
    """Chave Suno: BYOK do usuário (Configuração de Dados Híbridos) ou variável de ambiente."""
    key = (get_user_suno_api_key(db, user) or (settings.suno_api_key or "").strip()).strip()
    return key or ""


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
    db: Session = Depends(get_db),
):
    """
    Cria tarefa de geração na API Suno (2 faixas por request).
    Com wait=true, faz polling até concluir e retorna as URLs de áudio e capa.
    Usa chave Suno da Configuração de Dados Híbridos (BYOK) ou SUNO_API_KEY do servidor.
    """
    api_key = _suno_api_key(db, current_user)
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Suno não configurado. Configure em Configuração de Dados Híbridos (Suno) ou defina SUNO_API_KEY no servidor.",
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
        api_key=api_key,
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
    db: Session = Depends(get_db),
):
    """
    Consulta status e resultado de uma tarefa Suno (polling).
    Retorna status (PENDING, SUCCESS, ...) e tracks quando SUCCESS.
    """
    api_key = _suno_api_key(db, current_user)
    if not api_key:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Suno não configurado. Configure em Configuração de Dados Híbridos (Suno) ou SUNO_API_KEY no servidor.")
    client = SunoClient(api_key=api_key, callback_url=settings.suno_callback_url or "")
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
    db: Session = Depends(get_db),
):
    """
    Gera kit de canal de música: N faixas via Suno (batch), descrição viral (YOUTUBE_READY.txt)
    e SEO.txt. Persiste o kit na conta do usuário para listar em GET /api/music/kits.
    """
    api_key = _suno_api_key(db, current_user)
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Suno não configurado. Configure em Configuração de Dados Híbridos (Suno) ou SUNO_API_KEY no servidor.",
        )
    client = SunoClient(api_key=api_key, callback_url=settings.suno_callback_url or "https://example.com/suno-callback")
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
    use_case = GenerateMusicKitUseCase(suno_client=client)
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
    # Persistir kit na conta do usuário
    album_title = (body.album_title or "Mix 2026").strip()[:256]
    kit = MusicKit(
        user_id=current_user.id,
        album_title=album_title,
        task_ids=json.dumps(result.get("task_ids") or []),
        tracks=json.dumps(result.get("tracks") or []),
        youtube_ready_txt=result.get("youtube_ready_txt") or "",
        seo_txt=result.get("seo_txt") or "",
    )
    db.add(kit)
    db.commit()
    db.refresh(kit)
    # Incluir id e created_at no retorno para o frontend
    out = dict(result)
    out["id"] = str(kit.id)
    out["created_at"] = kit.created_at.isoformat() if kit.created_at else None
    return out


@router.get("/kits")
def list_music_kits(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Lista os kits de música da conta do usuário (gerados via Suno Master Studio).
    Ordenado por created_at decrescente.
    """
    rows = (
        db.query(MusicKit)
        .filter(MusicKit.user_id == current_user.id)
        .order_by(MusicKit.created_at.desc())
        .limit(100)
        .all()
    )
    kits = []
    for r in rows:
        tracks = []
        if r.tracks:
            try:
                tracks = json.loads(r.tracks)
            except (TypeError, ValueError):
                pass
        kits.append({
            "id": str(r.id),
            "album_title": r.album_title,
            "tracks": tracks,
            "youtube_ready_txt": r.youtube_ready_txt or "",
            "seo_txt": r.seo_txt or "",
            "created_at": r.created_at.isoformat() if r.created_at else None,
        })
    return {"kits": kits}


@router.delete("/kits/{kit_id}")
def delete_music_kit(
    kit_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Remove um kit da conta do usuário (só o dono pode remover)."""
    try:
        from uuid import UUID
        uid = UUID(kit_id)
    except (ValueError, TypeError):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Kit não encontrado.")
    kit = db.query(MusicKit).filter(MusicKit.id == uid, MusicKit.user_id == current_user.id).first()
    if not kit:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Kit não encontrado.")
    db.delete(kit)
    db.commit()
    return {"ok": True}


REMIX_PRESET_IDS = frozenset({"acoustic_soul", "cyberpunk_drift", "bossa_nova_lounge", "mandelao_808", "lofi_study_mix"})


# Limites Suno: até 8 min (geral), stream recomendado 1–10MB, obrigatório >10MB; URL até 100MB.
UPLOAD_AUDIO_MAX_BYTES = 100 * 1024 * 1024  # 100MB (alinhado ao limite Suno para upload)
ALLOWED_AUDIO_EXTENSIONS = (".mp3", ".wav", ".m4a", ".flac")


@router.post("/upload-audio")
async def upload_audio_for_remix(
    file: UploadFile = File(..., description="Arquivo de áudio MP3/WAV/FLAC/M4A (recomendado MP3, até 8 min)"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Envia um áudio para usar como referência em um remix/cover (File Stream / multipart).
    Formatos: MP3 (recomendado), WAV, M4A, FLAC. Duração máxima recomendada: 8 minutos.
    Retorna upload_url para passar em POST /generate-remix.
    """
    api_key = _suno_api_key(db, current_user)
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Suno não configurado. Configure em Configuração de Dados Híbridos (Suno) ou SUNO_API_KEY no servidor.",
        )
    if not file.filename or not file.filename.lower().endswith(ALLOWED_AUDIO_EXTENSIONS):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Envie um arquivo de áudio: MP3 (recomendado), WAV, M4A ou FLAC.",
        )
    content = await file.read()
    if len(content) > UPLOAD_AUDIO_MAX_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Arquivo muito grande (máx. {UPLOAD_AUDIO_MAX_BYTES // (1024*1024)}MB).",
        )
    client = SunoClient(
        api_key=api_key,
        callback_url=settings.suno_callback_url or "https://example.com/suno-callback",
    )
    try:
        upload_url = client.upload_audio_file(content, filename=file.filename or "audio.mp3")
    except SunoAPIError as e:
        msg = (e.detail or str(e) or "Erro no upload do áudio (verifique SUNO_API_KEY e formato do ficheiro).").strip()
        logging.getLogger(__name__).warning("Suno upload_audio_file failed: %s", msg, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=msg or "Erro no upload do áudio.",
        )
    return {"upload_url": upload_url}


class GenerateRemixRequest(BaseModel):
    """Body para gerar remix/cover a partir de um áudio enviado."""
    upload_url: str = Field(..., description="URL retornada por POST /upload-audio")
    remix_preset: str = Field(..., description="Preset: acoustic_soul, cyberpunk_drift, bossa_nova_lounge, mandelao_808, lofi_study_mix")
    influence: int = Field(65, ge=0, le=100, description="Fidelidade à melodia original (0–100), mapeado para audioWeight")
    title: str = Field("TubeQuant Remix", max_length=80)
    model: str = Field("V5", description="V4, V4_5, V4_5PLUS, V4_5ALL, V5 (default V5 para upload-cover)")
    wait: bool = Field(False, description="Se True, aguarda conclusão e retorna tracks")


@router.post("/generate-remix")
def generate_remix(
    body: GenerateRemixRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Gera um cover/remix do áudio em outro estilo usando o preset escolhido.
    Requer upload_url de POST /upload-audio.
    """
    api_key = _suno_api_key(db, current_user)
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Suno não configurado. Configure em Configuração de Dados Híbridos (Suno) ou SUNO_API_KEY no servidor.",
        )
    preset = (body.remix_preset or "").strip().lower().replace(" ", "_")
    if preset not in REMIX_PRESET_IDS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"remix_preset inválido. Use: {', '.join(sorted(REMIX_PRESET_IDS))}.",
        )
    config = StyleConfig(genre_base="", remix_preset=preset, instrumental=True)
    style_prompt = build_suno_prompt(config)
    audio_weight = body.influence / 100.0
    client = SunoClient(
        api_key=api_key,
        callback_url=settings.suno_callback_url or "https://example.com/suno-callback",
    )
    try:
        task_id = client.create_cover_task(
            upload_url=body.upload_url,
            style=style_prompt,
            title=(body.title or "TubeQuant Remix").strip()[:80],
            instrumental=True,
            model=body.model,
            audio_weight=audio_weight,
        )
    except SunoAPIError as e:
        msg = (e.detail or str(e) or "Erro ao criar tarefa de cover na Suno.").strip()
        logging.getLogger(__name__).warning("Suno create_cover_task failed: %s", msg)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=msg,
        )
    if not body.wait:
        return {"task_id": task_id, "message": "Tarefa de remix criada. Use GET /api/music/generate/record-info?taskId=... para consultar."}
    try:
        info = client.wait_for_completion(task_id, max_wait_seconds=300, poll_interval=10)
    except SunoAPIError as e:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=e.detail or str(e))
    return {"task_id": task_id, "status": info.get("status"), "tracks": info.get("suno_data", [])}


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
