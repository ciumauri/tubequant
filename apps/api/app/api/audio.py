"""
API endpoints para geração de áudio (TTS).
ElevenLabs, AWS Polly, Noiz.ai — BYOK.
Múltiplas configs por provedor (várias chaves).
"""
import json
import logging
import os
import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field, model_validator
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.config import settings
from app.core.database import get_db, SessionLocal
from app.models.user import User
from app.models.narration_task import NarrationTask
from app.services.audio_config_service import AudioConfigService, AUDIO_PROVIDERS
from app.audio.application.use_cases import GenerateNarrationUseCase
from app.audio.application.use_cases.generate_narration_use_case import _concat_mp3_files
from app.audio.application.services import TextSplitterService
from app.audio.domain import AudioProviderError
from app.audio.utils import ensure_audio_output_dir
from app.audio.infrastructure.providers.noiz_ai_provider import fetch_all_noiz_voices
from app.audio.infrastructure.providers.aws_polly_catalog import fetch_all_polly_voices
from app.services.generated_narration_storage import (
    finalize_narration_storage,
    get_narration_bytes_from_r2,
)
from app.services.platform_settings_service import get_hidden_audio_provider_ids

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/audio", tags=["audio"])


def _rel_under_audio_storage(abs_path: str) -> str:
    """Path relativo sob storage/audio para URLs de download."""
    base_dir = os.path.abspath("storage/audio")
    abs_norm = os.path.abspath(abs_path)
    if abs_norm.startswith(base_dir):
        rel = os.path.relpath(abs_norm, base_dir)
    else:
        rel = os.path.basename(abs_norm)
    return rel.replace(os.sep, "/")


def get_audio_config_service(db: Session = Depends(get_db)) -> AudioConfigService:
    """Dependency para obter serviço de config de áudio."""
    key = settings.encryption_key or "default-encryption-key-change-in-production"
    return AudioConfigService(db, key)


class NarrationSegmentInput(BaseModel):
    """Um segmento atômico (ex.: beat PicoClaw)."""
    index: int = Field(..., ge=0, description="Ordem na timeline")
    text: str = Field(..., min_length=1, description="Texto narrado neste segmento")
    timestamp: Optional[str] = Field(
        None, description='Referência temporal opcional (ex.: "0:00-0:09")'
    )


class NarrationGenerationOptions(BaseModel):
    """Opções do modo segmentado."""
    generate_master: bool = Field(True, description="Concatenar MP3 único para preview")
    max_parallel_segments: int = Field(5, ge=1, le=16)
    max_retries_per_segment: int = Field(3, ge=1, le=8)


class GenerateNarrationRequest(BaseModel):
    """Request para geração de narração (monolítico ou segmentado)."""
    text: Optional[str] = Field(
        None,
        description="Modo clássico: roteiro inteiro (dividido por sentenças no use case)",
    )
    segments: Optional[List[NarrationSegmentInput]] = Field(
        None,
        description="Modo segmentado: ignora divisão por sentenças; um TTS por item",
    )
    options: Optional[NarrationGenerationOptions] = None
    project_id: Optional[str] = Field(None, description="ID do projeto para organizar no storage")
    config_id: Optional[str] = Field(None, description="ID da config de áudio. Se omitido, usa a primária.")
    voice_id: Optional[str] = Field(None, description="Override: ID/nome da voz para o provider")
    model_id: Optional[str] = Field(None, description="Override: modelo (ElevenLabs)")
    voice_settings: Optional[Dict[str, Any]] = Field(
        None, description="Override: parâmetros específicos (ex.: kokoro lang_code/speed, polly engine)"
    )

    @model_validator(mode="after")
    def text_or_segments(self) -> "GenerateNarrationRequest":
        if self.segments and len(self.segments) > 0:
            return self
        if self.text and str(self.text).strip():
            return self
        raise ValueError("Informe `text` não vazio ou `segments` com pelo menos um item.")


class NarrationSegmentResultItem(BaseModel):
    index: int
    file_path: Optional[str] = None
    duration_sec: Optional[float] = None
    status: str
    timestamp_ref: Optional[str] = None
    error: Optional[str] = None
    download_url: Optional[str] = None


class GenerateNarrationResponse(BaseModel):
    """Response da geração de narração."""
    file_path: str = Field(
        ...,
        description="Path relativo do master ou arquivo principal",
    )
    download_url: str = Field(..., description="URL para download do arquivo principal")
    provider: str = Field(..., description="Provedor usado (elevenlabs, aws_polly, etc.)")
    partial_success: bool = Field(False, description="Alguns segmentos falharam (modo segmentado)")
    failed_indices: Optional[List[int]] = Field(
        None,
        description="Beats que falharam TTS (modo segmentado); vazio se todos OK",
    )
    segment_errors: Optional[List[Dict[str, Any]]] = Field(
        None, description="Lista de {index, message} quando há falhas parciais"
    )
    segments: Optional[List[NarrationSegmentResultItem]] = None


class GenerateNarrationAsyncResponse(BaseModel):
    """Response ao disparar geração assíncrona."""
    task_id: str = Field(..., description="ID da tarefa para consultar status")
    message: str = Field(default="Geração iniciada. Consulte o status pelo task_id.")
    status_url: str = Field(..., description="URL para polling: GET /api/audio/status/{task_id}")


class NarrationStatusResponse(BaseModel):
    """Status da tarefa de narração assíncrona."""
    task_id: str = Field(..., description="ID da tarefa")
    status: str = Field(..., description="pending | processing | completed | failed")
    progress: int = Field(..., ge=0, le=100, description="Percentual 0–100")
    total_chunks: Optional[int] = Field(None, description="Total de partes")
    current_step: Optional[str] = Field(None, description="Ex.: Gerando parte 2 de 5...")
    result_path: Optional[str] = Field(None, description="Path relativo quando completed")
    download_url: Optional[str] = Field(None, description="URL para download quando completed")
    error_message: Optional[str] = Field(None, description="Erro quando status=failed")
    partial_success: Optional[bool] = Field(
        None,
        description="True se houve sucesso parcial (alguns beats OK, outros falharam); só modo segmentado",
    )
    failed_indices: Optional[List[int]] = Field(
        None,
        description="Índices dos beats com falha de TTS; facilita retry seletivo na UI sem varrer segment_results",
    )
    segment_results: Optional[List[NarrationSegmentResultItem]] = Field(
        None,
        description="Metadados completos por segmento (path, duração, status, URLs)",
    )


def _failed_indices_from_segment_payload(payload: Dict[str, Any]) -> List[int]:
    """Deriva índices falhados a partir de errors[] ou status failed em segments[]."""
    seen: set[int] = set()
    for e in payload.get("errors") or []:
        if isinstance(e, dict) and e.get("index") is not None:
            seen.add(int(e["index"]))
    if seen:
        return sorted(seen)
    for s in payload.get("segments") or []:
        if not isinstance(s, dict):
            continue
        if str(s.get("status", "")).lower() != "failed":
            continue
        idx = s.get("index")
        if idx is not None:
            seen.add(int(idx))
    return sorted(seen)


def _get_use_case() -> GenerateNarrationUseCase:
    """Factory do use case."""
    return GenerateNarrationUseCase()


def _finalize_segmented_outputs(
    raw: Dict[str, Any], user_id: str
) -> tuple[str, List[Dict[str, Any]]]:
    """Upload R2 por path único; devolve (rel_path principal, lista segmentos com paths relativos)."""
    primary_abs = raw.get("master_path")
    if not primary_abs:
        for o in sorted(raw["segments"], key=lambda x: x["index"]):
            if o["status"] == "success" and o.get("path"):
                primary_abs = o["path"]
                break
    if not primary_abs:
        raise ValueError("Nenhum áudio gerado.")

    seen_rel: set[str] = set()
    paths_order: List[str] = []
    if raw.get("master_path"):
        paths_order.append(raw["master_path"])
    for o in raw["segments"]:
        if o["status"] == "success" and o.get("path"):
            paths_order.append(o["path"])
    for p in paths_order:
        rel = _rel_under_audio_storage(p)
        if rel in seen_rel:
            continue
        seen_rel.add(rel)
        finalize_narration_storage(p, user_id, rel)

    rel_primary = _rel_under_audio_storage(primary_abs)
    api_segments: List[Dict[str, Any]] = []
    for o in raw["segments"]:
        rel = _rel_under_audio_storage(o["path"]) if o.get("path") else None
        api_segments.append(
            {
                "index": o["index"],
                "file_path": rel,
                "duration_sec": o.get("duration_sec"),
                "status": o["status"],
                "timestamp_ref": o.get("timestamp_ref"),
                "error": o.get("error"),
                "download_url": f"/api/audio/download/{rel}" if rel else None,
            }
        )
    return rel_primary, api_segments


def _run_narration_background(
    task_id: str,
    text: Optional[str],
    user_id: str,
    config_id: str,
    project_id: Optional[str],
    voice_id: Optional[str] = None,
    model_id: Optional[str] = None,
    voice_settings: Optional[Dict[str, Any]] = None,
    segments: Optional[List[Dict[str, Any]]] = None,
    options: Optional[Dict[str, Any]] = None,
) -> None:
    """
    Worker em background: modo sentenças (legado) ou modo segmentado (paralelo + ffprobe).
    """
    db = SessionLocal()
    try:
        task = db.query(NarrationTask).filter(NarrationTask.id == task_id).first()
        if not task:
            logger.warning("NarrationTask %s não encontrada", task_id)
            return
        enc_key = settings.encryption_key or "default-encryption-key-change-in-production"
        audio_svc = AudioConfigService(db, enc_key)
        try:
            provider, credentials, settings_dict = audio_svc.get_user_audio_credentials(
                user_id, config_id
            )
        except ValueError:
            task.status = "failed"
            task.error_message = "Config de áudio não encontrada."
            db.commit()
            return
        if voice_id is not None:
            settings_dict["voice_id"] = voice_id
        if model_id:
            settings_dict["model_id"] = model_id
        if isinstance(voice_settings, dict) and voice_settings:
            settings_dict.update(voice_settings)

        use_case = _get_use_case()

        if segments and len(segments) > 0:
            opts = options or {}
            task.total_chunks = len(segments)
            task.status = "processing"
            task.progress = 5
            task.current_step = f"Sintetizando {len(segments)} segmento(s) em paralelo..."
            db.commit()
            try:
                raw = use_case.execute_segmented(
                    provider_name=provider,
                    segments=segments,
                    credentials=credentials,
                    settings=settings_dict,
                    project_id=project_id,
                    generate_master=bool(opts.get("generate_master", True)),
                    max_parallel=int(opts.get("max_parallel_segments", 5)),
                    max_retries_per_segment=int(opts.get("max_retries_per_segment", 3)),
                )
            except Exception as e:
                logger.exception("Narração segmentada falhou task_id=%s", task_id)
                task.status = "failed"
                task.error_message = str(e)[:2000]
                db.commit()
                return

            if not raw["any_success"]:
                task.status = "failed"
                errs = raw.get("errors") or []
                task.error_message = (
                    "Todos os segmentos falharam. "
                    + "; ".join(f"#{e.get('index')}: {e.get('message', '')}" for e in errs)[:1900]
                )
                task.progress = 100
                db.commit()
                return

            try:
                rel_primary, api_segments = _finalize_segmented_outputs(raw, user_id)
            except Exception as ex:
                logger.exception("Finalize segmentado task_id=%s", task_id)
                task.status = "failed"
                task.error_message = str(ex)[:2000]
                db.commit()
                return

            task.result_path = rel_primary
            task.progress = 100
            task.status = "completed"
            task.current_step = "Concluído"
            fi = _failed_indices_from_segment_payload(
                {"errors": raw.get("errors") or [], "segments": raw.get("segments") or []}
            )
            task.result_payload_json = json.dumps(
                {
                    "partial_success": raw["partial_success"],
                    "errors": raw["errors"],
                    "failed_indices": fi,
                    "segments": api_segments,
                },
                ensure_ascii=False,
            )
            db.commit()
            audio_svc.mark_last_used(user_id, config_id)
            logger.info(
                "Narração segmentada concluída task_id=%s master=%s partial=%s",
                task_id,
                task.result_path,
                raw["partial_success"],
            )
            return

        # ── Legado: divisão por sentenças ─────────────────────────────────
        splitter = TextSplitterService()
        chunks = splitter.split_by_sentences(text or "", max_chars=1500)
        task.total_chunks = len(chunks)
        task.status = "processing"
        task.progress = 0
        task.current_step = f"Gerando parte 1 de {len(chunks)}..." if chunks else "Preparando..."
        db.commit()
        storage_dir = "storage/audio"
        if project_id:
            base_dir = os.path.join(storage_dir, f"project_{project_id}")
        else:
            base_dir = storage_dir
        ensure_audio_output_dir(base_dir)
        final_filename = f"narration_async_{uuid.uuid4().hex}.mp3"
        final_path = os.path.abspath(os.path.join(base_dir, final_filename))
        temp_paths: List[str] = []
        try:
            for i, chunk in enumerate(chunks):
                task.progress = int((i / len(chunks)) * 90)
                task.current_step = f"Gerando parte {i + 1} de {len(chunks)}..."
                db.commit()
                part_path = os.path.abspath(os.path.join(base_dir, f"part_{task_id}_{i}.mp3"))
                use_case.execute_single_chunk(
                    provider, chunk, credentials, settings_dict, part_path
                )
                temp_paths.append(part_path)
                task.progress = int(((i + 1) / len(chunks)) * 90)
                task.current_step = f"Gerando parte {i + 1} de {len(chunks)}..."
                db.commit()
            if len(temp_paths) == 1:
                import shutil

                shutil.move(temp_paths[0], final_path)
            else:
                _concat_mp3_files(temp_paths, final_path)
            base_abs = os.path.abspath("storage/audio")
            rel_path = os.path.relpath(final_path, base_abs)
            task.result_path = rel_path.replace(os.sep, "/")
            task.progress = 100
            task.status = "completed"
            task.current_step = "Concluído"
            db.commit()
            audio_svc.mark_last_used(user_id, config_id)
            finalize_narration_storage(final_path, user_id, task.result_path)
            logger.info("Narração assíncrona concluída task_id=%s result_path=%s", task_id, task.result_path)
            for p in temp_paths:
                try:
                    if os.path.isfile(p):
                        os.unlink(p)
                except OSError as err:
                    logger.warning("Não foi possível remover temp %s: %s", p, err)
        except Exception as e:
            logger.exception("Narração assíncrona falhou (task_id=%s): %s", task_id, e)
            task.status = "failed"
            task.error_message = str(e)[:2000]
            db.commit()
    finally:
        db.close()


class TestConnectionRequest(BaseModel):
    provider_id: str = Field(..., description="elevenlabs ou noiz_ai")
    credentials: Dict[str, Any] = Field(..., description="api_key")


class TestAudioRequest(BaseModel):
    """Request para gerar áudio de teste (sem salvar config)."""
    provider_id: str = Field(..., description="elevenlabs, noiz_ai ou aws_polly")
    credentials: Dict[str, Any] = Field(..., description="api_key ou access_key/secret_key/region para Polly")
    voice_id: Optional[str] = Field(None, description="ID da voz. Obrigatório para ElevenLabs; Polly default Camila.")
    model_id: Optional[str] = Field(None, description="Modelo (ElevenLabs). Default: eleven_multilingual_v2")
    voice_settings: Optional[Dict[str, Any]] = Field(None, description="engine para Polly (standard/neural)")


@router.post("/test-connection")
def test_audio_connection(
    body: TestConnectionRequest,
    current_user: User = Depends(get_current_user),
):
    """Testa se a API key funciona. Não salva nada."""
    provider = (body.provider_id or "").strip().lower()
    creds = body.credentials or {}
    api_key = (creds.get("api_key") or "").strip()
    if not api_key:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="api_key é obrigatória")

    if provider == "elevenlabs":
        import httpx
        from app.audio.utils import get_http_proxy

        proxy = get_http_proxy()
        try:
            # Usa /v1/voices em vez de /v1/user — user exige permissão user_read; voices é o que importa para TTS
            with httpx.Client(timeout=15.0, proxy=proxy, trust_env=True) as client:
                r = client.get("https://api.elevenlabs.io/v1/voices", headers={"xi-api-key": api_key})
            if r.status_code == 200:
                return {"success": True, "message": "Conexão OK. Chave válida."}
            # Diagnóstico: retorna status e corpo para identificar se é ElevenLabs ou proxy
            body_preview = (r.text or "")[:200].replace("\n", " ")
            msg = f"ElevenLabs retornou {r.status_code}"
            if r.status_code == 401:
                msg = "API key inválida ou expirada."
            return {
                "success": False,
                "message": msg,
                "debug": {
                    "status": r.status_code,
                    "body_preview": body_preview,
                    "used_proxy": proxy is not None,
                },
            }
        except Exception as e:
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(e))

    if provider == "noiz_ai":
        import httpx
        from app.audio.utils import get_http_proxy

        proxy = get_http_proxy()
        try:
            with httpx.Client(timeout=15.0, proxy=proxy, trust_env=True) as client:
                r = client.get("https://noiz.ai/v1/voices", headers={"Authorization": api_key})
            if r.status_code == 200:
                return {"success": True, "message": "Conexão OK."}
            body_preview = (r.text or "")[:200].replace("\n", " ")
            return {
                "success": False,
                "message": "API key inválida." if r.status_code == 401 else f"Noiz.ai retornou {r.status_code}",
                "debug": {"status": r.status_code, "body_preview": body_preview, "used_proxy": proxy is not None},
            }
        except Exception as e:
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(e))

    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Use elevenlabs ou noiz_ai.")


# Noiz.ai: lista completa vem da API (built-in + custom). Ver GET /api/audio/noiz/voices e
# https://docs.noiz.ai/api-documentation/voices
NOIZ_VOICES_PLACEHOLDER: List[Dict[str, Any]] = []

# Kokoro-82M — vozes = ficheiros em hexgrad/Kokoro-82M (Hugging Face) voices/*.pt
# Prefixo da voz → lang_code do KPipeline: pf/pm→p, af/am→a, bf/bm→b, ef/em→e, ff→f, hf/hm→h, if/im→i, jf/jm→j, zf/zm→z
_KOKORO_VOICE_IDS: Dict[str, List[str]] = {
    "p": [
        "pf_dora",
        "pm_alex",
        "pm_santa",
    ],
    "a": [
        "af_alloy",
        "af_aoede",
        "af_bella",
        "af_heart",
        "af_jessica",
        "af_kore",
        "af_nicole",
        "af_nova",
        "af_river",
        "af_sarah",
        "af_sky",
        "am_adam",
        "am_echo",
        "am_eric",
        "am_fenrir",
        "am_liam",
        "am_michael",
        "am_onyx",
        "am_puck",
        "am_santa",
    ],
    "b": [
        "bf_alice",
        "bf_emma",
        "bf_isabella",
        "bf_lily",
        "bm_daniel",
        "bm_fable",
        "bm_george",
        "bm_lewis",
    ],
    "e": [
        "ef_dora",
        "em_alex",
        "em_santa",
    ],
    "f": [
        "ff_siwis",
    ],
    "h": [
        "hf_alpha",
        "hf_beta",
        "hm_omega",
        "hm_psi",
    ],
    "i": [
        "if_sara",
        "im_nicola",
    ],
    "j": [
        "jf_alpha",
        "jf_gongitsune",
        "jf_nezumi",
        "jf_tebukuro",
        "jm_kumo",
    ],
    "z": [
        "zf_xiaobei",
        "zf_xiaoni",
        "zf_xiaoxiao",
        "zf_xiaoyi",
        "zm_yunjian",
        "zm_yunxi",
        "zm_yunxia",
        "zm_yunyang",
    ],
}
_KOKORO_REGION_LABEL = {
    "p": "PT-BR",
    "a": "EN-US",
    "b": "EN-GB",
    "e": "ES",
    "f": "FR",
    "h": "HI",
    "i": "IT",
    "j": "JA",
    "z": "ZH",
}

KOKORO_VOICES: List[Dict[str, str]] = []
for _hint, _ids in _KOKORO_VOICE_IDS.items():
    _region = _KOKORO_REGION_LABEL[_hint]
    for _vid in _ids:
        _tail = _vid.split("_", 1)[1].replace("_", " ").title()
        KOKORO_VOICES.append(
            {"id": _vid, "name": f"{_tail} ({_region})", "lang_hint": _hint}
        )

TEST_AUDIO_PHRASE = "Olá, este é um teste de voz."


@router.post("/test-audio", response_model=GenerateNarrationResponse)
def test_audio_generation(
    body: TestAudioRequest,
    current_user: User = Depends(get_current_user),
):
    """
    Gera um áudio de teste com as credenciais e voice_id informados.
    Não salva config. Útil para validar voz antes de salvar.
    """
    provider = (body.provider_id or "").strip().lower()
    if provider not in ("elevenlabs", "noiz_ai", "aws_polly", "kokoro"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Use elevenlabs, noiz_ai, aws_polly ou kokoro.",
        )

    creds = body.credentials or {}
    voice_id = (body.voice_id or "").strip()
    credentials: Dict[str, Any]
    settings: Dict[str, Any]

    if provider == "kokoro":
        credentials = {}
        dev = (creds.get("device") or "").strip().lower()
        if dev and dev not in ("auto", "default"):
            credentials["device"] = dev
        settings = {
            "voice_id": voice_id or "pf_dora",
            "lang_code": (body.voice_settings or {}).get("lang_code") or "p",
            "speed": float((body.voice_settings or {}).get("speed") or 1.0),
        }
    elif provider == "aws_polly":
        access_key = (creds.get("access_key") or "").strip()
        secret_key = (creds.get("secret_key") or "").strip()
        if not access_key or not secret_key:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="access_key e secret_key são obrigatórios para AWS Polly.",
            )
        credentials = {
            "access_key": access_key,
            "secret_key": secret_key,
            "region": (creds.get("region") or "us-east-1").strip(),
        }
        settings = {"voice_id": voice_id or "Camila"}
        if body.voice_settings and body.voice_settings.get("engine"):
            settings["engine"] = body.voice_settings.get("engine")
    else:
        api_key = (creds.get("api_key") or "").strip()
        if not api_key:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="api_key é obrigatória")
        credentials = {"api_key": api_key}
        if not voice_id and provider == "noiz_ai":
            voice_id = "883b6b7c"  # Noiz.ai: The Mentor (Alex)
        settings = {"voice_id": voice_id}
        if provider == "elevenlabs" and body.model_id:
            settings["model_id"] = body.model_id.strip()

    if provider == "elevenlabs" and not voice_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="voice_id é obrigatório para ElevenLabs")

    use_case = _get_use_case()
    try:
        file_path = use_case.execute(
            provider_name=provider,
            text=TEST_AUDIO_PHRASE,
            credentials=credentials,
            settings=settings,
            project_id=None,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except AudioProviderError as e:
        code = status.HTTP_400_BAD_REQUEST if e.status_code in (401, 404, 422) else status.HTTP_502_BAD_GATEWAY
        if e.status_code == 429:
            code = status.HTTP_429_TOO_MANY_REQUESTS
        raise HTTPException(status_code=code, detail=e.message)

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


# Vozes premade ElevenLabs (plano free) — IDs oficiais
ELEVENLABS_VOICES = [
    {"id": "pNInz6obpg8ndEao7m8p", "name": "Adam", "free": True},
    {"id": "ErXw9S1kgoSYOQnuVLeB", "name": "Antoni", "free": True},
    {"id": "21m00Tcm4TlvDq8ikWAM", "name": "Rachel", "free": True},
    {"id": "EXAVITQu4vr4xnSDxMaL", "name": "Bella", "free": True},
]
# Modelos: free = plano gratuito (10k chars/mês)
ELEVENLABS_MODELS = [
    {"id": "eleven_multilingual_v2", "name": "Multilingual v2", "free": True},
    {"id": "eleven_multilingual_v1", "name": "Multilingual v1", "free": True},
    {"id": "eleven_flash_v2_5", "name": "Flash v2.5 (rápido)", "free": False},
    {"id": "eleven_turbo_v2_5", "name": "Turbo v2.5", "free": False},
]

# Polly: vozes completas via GET /api/audio/polly/voices (DescribeVoices na região da config).
AWS_POLLY_VOICES_PLACEHOLDER: List[Dict[str, Any]] = []
AWS_POLLY_ENGINES = [
    {"id": "generative", "name": "Generative"},
    {"id": "neural", "name": "Neural (recomendado)"},
    {"id": "long-form", "name": "Long-form"},
    {"id": "standard", "name": "Standard"},
]


@router.get("/providers")
def list_providers(db: Session = Depends(get_db)):
    """
    Lista provedores de áudio disponíveis.
    ElevenLabs inclui vozes e modelos (free/paid). Polly inclui vozes e engines.
    """
    hidden = get_hidden_audio_provider_ids(db)
    all_providers = [
        {
            "id": "elevenlabs",
            "name": "ElevenLabs",
            "docs": "https://elevenlabs.io/docs",
            "voices": ELEVENLABS_VOICES,
            "models": ELEVENLABS_MODELS,
        },
        {
            "id": "aws_polly",
            "name": "AWS Polly",
            "docs": "https://docs.aws.amazon.com/polly/",
            "voices": AWS_POLLY_VOICES_PLACEHOLDER,
            "voices_dynamic": True,
            "engines": AWS_POLLY_ENGINES,
        },
        {
            "id": "noiz_ai",
            "name": "Noiz.ai",
            "docs": "https://docs.noiz.ai/api-documentation/voices",
            "voices": NOIZ_VOICES_PLACEHOLDER,
            "voices_dynamic": True,
        },
        {
            "id": "kokoro",
            "name": "Kokoro (local)",
            "docs": "https://github.com/hexgrad/kokoro",
            "voices": KOKORO_VOICES,
            "languages": [
                {"id": "p", "name": "PT-BR"},
                {"id": "a", "name": "EN-US"},
                {"id": "b", "name": "EN-GB"},
                {"id": "e", "name": "ES"},
                {"id": "f", "name": "FR"},
                {"id": "h", "name": "Hindi"},
                {"id": "i", "name": "IT"},
                {"id": "j", "name": "JA"},
                {"id": "z", "name": "ZH"},
            ],
        },
    ]
    return {
        "providers": [p for p in all_providers if p["id"] not in hidden],
    }


@router.get("/noiz/voices")
def list_noiz_voices_catalog(
    config_id: str = Query(..., description="Config de áudio do usuário (provider noiz_ai)"),
    current_user: User = Depends(get_current_user),
    audio_svc: AudioConfigService = Depends(get_audio_config_service),
):
    """
    Lista todas as vozes Noiz.ai disponíveis para a API key da config (built-in + custom),
    com paginação na API conforme https://docs.noiz.ai/api-documentation/voices
    """
    try:
        provider, credentials, _ = audio_svc.get_user_audio_credentials(
            str(current_user.id), config_id
        )
    except ValueError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Config de áudio não encontrada.")
    if provider != "noiz_ai":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Esta configuração não é Noiz.ai.",
        )
    api_key = (credentials.get("api_key") or "").strip()
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="API key do Noiz.ai não configurada nesta config.",
        )
    try:
        voices = fetch_all_noiz_voices(api_key)
    except AudioProviderError as e:
        code = status.HTTP_401_UNAUTHORIZED if e.status_code == 401 else status.HTTP_502_BAD_GATEWAY
        raise HTTPException(status_code=code, detail=e.message)
    return {"voices": voices, "total": len(voices)}


@router.get("/polly/voices")
def list_polly_voices_catalog(
    config_id: str = Query(..., description="Config de áudio do usuário (provider aws_polly)"),
    current_user: User = Depends(get_current_user),
    audio_svc: AudioConfigService = Depends(get_audio_config_service),
):
    """
    Lista todas as vozes AWS Polly da região da config (DescribeVoices com paginação).
    """
    try:
        provider, credentials, _ = audio_svc.get_user_audio_credentials(
            str(current_user.id), config_id
        )
    except ValueError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Config de áudio não encontrada.")
    if provider != "aws_polly":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Esta configuração não é AWS Polly.",
        )
    access_key = (credentials.get("access_key") or "").strip()
    secret_key = (credentials.get("secret_key") or "").strip()
    region = (credentials.get("region") or "us-east-1").strip()
    if not access_key or not secret_key:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="access_key e secret_key são obrigatórios nesta config.",
        )
    try:
        payload = fetch_all_polly_voices(access_key, secret_key, region)
    except AudioProviderError as e:
        code = status.HTTP_401_UNAUTHORIZED if e.status_code == 401 else status.HTTP_502_BAD_GATEWAY
        raise HTTPException(status_code=code, detail=e.message)
    return payload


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
    provider_id: str = Field(..., description="elevenlabs, aws_polly, noiz_ai, kokoro")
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
        last_used_at=str(cfg["last_used_at"]) if cfg.get("last_used_at") else None,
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


@router.post("/generate-narration-async", response_model=GenerateNarrationAsyncResponse)
def generate_narration_async(
    request: GenerateNarrationRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    audio_svc: AudioConfigService = Depends(get_audio_config_service),
):
    """
    Dispara a geração de narração em background. Retorna imediatamente com task_id.
    Use GET /api/audio/status/{task_id} para polling e barra de progresso.
    """
    config_id = request.config_id or audio_svc.get_primary_config_id(str(current_user.id))
    if not config_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Configure o áudio em Configurações de Áudio: "
                "adicione pelo menos uma config e cadastre suas API keys."
            ),
        )
    try:
        audio_svc.get_user_audio_credentials(str(current_user.id), config_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Config de áudio não encontrada.",
        )
    try:
        config_uuid = uuid.UUID(config_id) if config_id else None
    except (ValueError, TypeError):
        config_uuid = None
    task = NarrationTask(
        user_id=current_user.id,
        config_id=config_uuid,
        project_id=request.project_id,
        status="pending",
        progress=0,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    seg_payload = [s.model_dump() for s in request.segments] if request.segments else None
    opts_payload = request.options.model_dump() if request.options else None
    background_tasks.add_task(
        _run_narration_background,
        str(task.id),
        request.text,
        str(current_user.id),
        config_id,
        request.project_id,
        request.voice_id,
        request.model_id,
        request.voice_settings,
        seg_payload,
        opts_payload,
    )
    return GenerateNarrationAsyncResponse(
        task_id=str(task.id),
        status_url=f"/api/audio/status/{task.id}",
    )


@router.get("/status/{task_id}", response_model=NarrationStatusResponse)
def get_narration_status(
    task_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Retorna o status da tarefa de narração assíncrona (para polling e barra de progresso).
    """
    task = (
        db.query(NarrationTask)
        .filter(
            NarrationTask.id == task_id,
            NarrationTask.user_id == current_user.id,
        )
        .first()
    )
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tarefa não encontrada")
    download_url = None
    if task.status == "completed" and task.result_path:
        download_url = f"/api/audio/download/{task.result_path}"
    partial_success = None
    failed_indices: Optional[List[int]] = None
    segment_results: Optional[List[NarrationSegmentResultItem]] = None
    if task.result_payload_json:
        try:
            payload = json.loads(task.result_payload_json)
            ps = payload.get("partial_success")
            partial_success = bool(ps) if ps is not None else None
            fi = payload.get("failed_indices")
            if isinstance(fi, list) and all(isinstance(x, int) for x in fi):
                failed_indices = sorted(set(fi))
            elif isinstance(fi, list):
                try:
                    failed_indices = sorted({int(x) for x in fi})
                except (TypeError, ValueError):
                    failed_indices = _failed_indices_from_segment_payload(payload)
            else:
                failed_indices = _failed_indices_from_segment_payload(payload)
            segs = payload.get("segments") or []
            segment_results = [
                NarrationSegmentResultItem(
                    index=int(s.get("index", 0)),
                    file_path=s.get("file_path"),
                    duration_sec=s.get("duration_sec"),
                    status=str(s.get("status", "")),
                    timestamp_ref=s.get("timestamp_ref"),
                    error=s.get("error"),
                    download_url=s.get("download_url"),
                )
                for s in segs
            ]
        except (json.JSONDecodeError, TypeError, ValueError):
            segment_results = None
            failed_indices = None
    return NarrationStatusResponse(
        task_id=str(task.id),
        status=task.status,
        progress=task.progress or 0,
        total_chunks=task.total_chunks,
        current_step=task.current_step,
        result_path=task.result_path,
        download_url=download_url,
        error_message=task.error_message,
        partial_success=partial_success,
        failed_indices=failed_indices,
        segment_results=segment_results,
    )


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
                "adicione pelo menos uma config (ElevenLabs, AWS Polly, Noiz.ai ou Kokoro) "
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

    # Overrides vindos do Kit Viral (runtime)
    if request.voice_id is not None:
        settings["voice_id"] = request.voice_id
    if request.model_id:
        settings["model_id"] = request.model_id
    if isinstance(request.voice_settings, dict) and request.voice_settings:
        settings.update(request.voice_settings)

    use_case = _get_use_case()

    if request.segments and len(request.segments) > 0:
        opts = request.options or NarrationGenerationOptions()
        try:
            raw = use_case.execute_segmented(
                provider_name=provider,
                segments=[s.model_dump() for s in request.segments],
                credentials=credentials,
                settings=settings,
                project_id=request.project_id,
                generate_master=opts.generate_master,
                max_parallel=opts.max_parallel_segments,
                max_retries_per_segment=opts.max_retries_per_segment,
            )
        except ValueError as e:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
        except AudioProviderError as e:
            code = status.HTTP_400_BAD_REQUEST if e.status_code in (401, 404, 422) else status.HTTP_502_BAD_GATEWAY
            if e.status_code == 429:
                code = status.HTTP_429_TOO_MANY_REQUESTS
            raise HTTPException(status_code=code, detail=e.message)

        if not raw["any_success"]:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Todos os segmentos de narração falharam.",
            )
        try:
            rel_primary, api_segments = _finalize_segmented_outputs(raw, str(current_user.id))
        except ValueError as e:
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))

        audio_svc.mark_last_used(str(current_user.id), config_id)
        items = [
            NarrationSegmentResultItem(
                index=int(s["index"]),
                file_path=s.get("file_path"),
                duration_sec=s.get("duration_sec"),
                status=str(s.get("status", "")),
                timestamp_ref=s.get("timestamp_ref"),
                error=s.get("error"),
                download_url=s.get("download_url"),
            )
            for s in api_segments
        ]
        return GenerateNarrationResponse(
            file_path=rel_primary,
            download_url=f"/api/audio/download/{rel_primary}",
            provider=provider,
            partial_success=raw["partial_success"],
            failed_indices=_failed_indices_from_segment_payload(
                {"errors": raw.get("errors") or [], "segments": raw.get("segments") or []}
            ),
            segment_errors=raw["errors"] or None,
            segments=items,
        )

    try:
        file_path = use_case.execute(
            provider_name=provider,
            text=request.text or "",
            credentials=credentials,
            settings=settings,
            project_id=request.project_id,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except AudioProviderError as e:
        # 400 para chave inválida, cota ou voz não encontrada; 429 para rate limit
        code = status.HTTP_400_BAD_REQUEST if e.status_code in (401, 404, 422) else status.HTTP_502_BAD_GATEWAY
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
    finalize_narration_storage(file_path, str(current_user.id), rel_path)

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
    Tenta ficheiro em storage/audio/; se não existir, lê do R2 (mesmo user_id).
    """
    if ".." in file_path or file_path.startswith("/"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Path inválido")
    full_path = os.path.abspath(os.path.normpath(os.path.join("storage/audio", file_path)))
    base_dir = os.path.abspath("storage/audio")
    if not full_path.startswith(base_dir):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Path inválido")
    if os.path.isfile(full_path):
        return FileResponse(full_path, media_type="audio/mpeg", filename=os.path.basename(full_path))
    rel = file_path.replace(os.sep, "/")
    remote = get_narration_bytes_from_r2(str(current_user.id), rel)
    if remote:
        return Response(
            content=remote,
            media_type="audio/mpeg",
            headers={
                "Content-Disposition": f'inline; filename="{os.path.basename(file_path)}"',
            },
        )
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Arquivo não encontrado")
