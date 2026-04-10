"""
Worker HTTP para RunPod (modo Pod): POST /render → 202 + render em background + webhook TubeQuant.

Espera o mesmo JSON que a API envia (build_runpod_render_input): config, r2, tubequant_webhook_url, etc.
Imagens: URLs https públicas ou chave de objeto R2 (sem prefixo http) com credenciais r2 no body.
"""

from __future__ import annotations

import asyncio
import io
import logging
import os
import tempfile
import uuid
from typing import Any, Callable, Dict, List, Optional

import boto3
import httpx
from fastapi import BackgroundTasks, FastAPI
from pydantic import BaseModel, Field

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("tubequant_runpod_worker")

app = FastAPI(title="TubeQuant RunPod Video Worker", version="1.0.0")


def _patch_nvenc_encoder() -> None:
    """Troca encode final para NVENC se GPU disponível (ffmpeg com h264_nvenc)."""
    if os.getenv("TUBEQUANT_USE_NVENC", "1").strip().lower() not in ("1", "true", "yes"):
        return
    try:
        import app.video.infrastructure.moviepy_video_builder as mvb
    except Exception as e:
        logger.warning("NVENC patch skipped (import moviepy builder): %s", e)
        return

    if getattr(mvb, "_tubequant_nvenc_patched", False):
        return

    orig = mvb._write_videofile

    def _write_nvenc(clip: object, output_path: str, fps: int = 30, progress_callback: Any = None) -> None:
        kwargs: Dict[str, Any] = {
            "fps": fps,
            "codec": "h264_nvenc",
            "threads": 0,
            "ffmpeg_params": ["-preset", "p4", "-pix_fmt", "yuv420p"],
        }
        logger_obj = mvb._make_progress_logger(progress_callback)
        if logger_obj is not None:
            kwargs["logger"] = logger_obj
        clip.write_videofile(output_path, **kwargs)

    mvb._write_videofile = _write_nvenc
    mvb._tubequant_nvenc_patched = True
    logger.info("MoviePy encode: h264_nvenc (GPU)")


def _s3_client(r2: Dict[str, str]):
    aid = (r2.get("account_id") or "").strip()
    return boto3.client(
        "s3",
        endpoint_url=f"https://{aid}.r2.cloudflarestorage.com",
        aws_access_key_id=(r2.get("access_key_id") or "").strip(),
        aws_secret_access_key=(r2.get("secret_access_key") or "").strip(),
        region_name="auto",
    )


def make_image_fetcher(r2: Dict[str, str]) -> Callable:
    bucket = (r2.get("bucket_name") or "").strip()
    has_r2 = bool(
        (r2.get("account_id") or "").strip()
        and (r2.get("access_key_id") or "").strip()
        and (r2.get("secret_access_key") or "").strip()
        and bucket
    )

    async def fetch(client: httpx.AsyncClient, src: str) -> io.BytesIO:
        raw = (src or "").strip()
        if raw.startswith("http://") or raw.startswith("https://"):
            r = await client.get(raw, timeout=120.0)
            r.raise_for_status()
            return io.BytesIO(r.content)
        if not has_r2:
            raise RuntimeError(
                "Imagem sem URL https e R2 não configurado no payload. "
                "Use URLs públicas ou chave de objeto R2 + credenciais r2."
            )

        def _sync_get() -> bytes:
            s3 = _s3_client(r2)
            key = raw.lstrip("/")
            obj = s3.get_object(Bucket=bucket, Key=key)
            return obj["Body"].read()

        loop = asyncio.get_event_loop()
        data = await loop.run_in_executor(None, _sync_get)
        return io.BytesIO(data)

    return fetch


def _upload_presigned(local_path: str, r2: Dict[str, str], user_id: str, project_id: Optional[str]) -> str:
    bucket = (r2.get("bucket_name") or "").strip()
    if not bucket:
        raise RuntimeError("R2 bucket_name ausente — necessário para enviar o MP4.")
    sub = (project_id or "default").strip() or "default"
    name = f"{user_id}_video_{uuid.uuid4().hex[:12]}.mp4"
    key = f"tubequant/{user_id}/{sub}/videos/{name}"
    s3 = _s3_client(r2)
    with open(local_path, "rb") as f:
        s3.upload_fileobj(f, bucket, key, ExtraArgs={"ContentType": "video/mp4"})
    url = s3.generate_presigned_url(
        "get_object",
        Params={"Bucket": bucket, "Key": key},
        ExpiresIn=60 * 60 * 24 * 7,
    )
    return url


async def _render_async(payload: Dict[str, Any]) -> List[str]:
    from app.video.domain import parse_video_config
    from app.video.infrastructure.moviepy_video_builder import build_videos_from_groups

    _patch_nvenc_encoder()
    cfg = payload.get("config")
    if not isinstance(cfg, list):
        raise ValueError("config deve ser lista de grupos")
    groups = parse_video_config(cfg)
    r2 = payload.get("r2") if isinstance(payload.get("r2"), dict) else {}
    uid = str(payload.get("tubequant_user_id") or "").strip()
    if not uid:
        raise ValueError("tubequant_user_id obrigatório")
    project_id = payload.get("project_id")
    if project_id is not None:
        project_id = str(project_id).strip() or None

    fetcher = make_image_fetcher(r2)
    with tempfile.TemporaryDirectory(prefix="tq_vid_") as tmp:
        paths = await build_videos_from_groups(
            groups,
            tmp,
            output_file_base="render",
            image_fetcher=fetcher,
        )
        if not paths:
            raise RuntimeError("Nenhum MP4 gerado")
        return [_upload_presigned(p, r2, uid, project_id) for p in paths]


def _webhook_post(webhook_url: str, body: Dict[str, Any]) -> None:
    with httpx.Client(timeout=60.0) as client:
        r = client.post(webhook_url, json=body)
        if r.status_code >= 400:
            logger.error("Webhook falhou HTTP %s: %s", r.status_code, r.text[:500])


def run_render_and_webhook(payload: Dict[str, Any]) -> None:
    webhook = (payload.get("tubequant_webhook_url") or "").strip()
    if not webhook:
        logger.error("tubequant_webhook_url ausente")
        return
    try:
        urls = asyncio.run(_render_async(payload))
        _webhook_post(
            webhook,
            {"status": "COMPLETED", "output": {"output_files": urls}},
        )
        logger.info("Render OK, %s arquivo(s), webhook enviado", len(urls))
    except Exception as e:
        logger.exception("Render falhou: %s", e)
        try:
            _webhook_post(
                webhook,
                {"status": "FAILED", "error": str(e)[:2000]},
            )
        except Exception as w:
            logger.error("Webhook de erro também falhou: %s", w)


class RenderBody(BaseModel):
    """Aceita dict extra (narration_path, etc.) ignorados nesta v1."""

    model_config = {"extra": "allow"}

    tubequant_task_id: Optional[str] = None
    tubequant_user_id: str = ""
    config: List[Dict[str, Any]] = Field(default_factory=list)
    project_id: Optional[str] = None
    tubequant_webhook_url: str = ""
    r2: Dict[str, str] = Field(default_factory=dict)


@app.get("/health")
def health() -> Dict[str, str]:
    return {"status": "ok", "service": "tubequant-runpod-video"}


@app.post("/render", status_code=202)
def render_endpoint(body: RenderBody, tasks: BackgroundTasks) -> Dict[str, Any]:
    payload = body.model_dump(exclude_none=True)
    if not payload.get("tubequant_webhook_url"):
        return {"status": "REJECTED", "error": "tubequant_webhook_url obrigatório"}
    if not payload.get("config"):
        return {"status": "REJECTED", "error": "config obrigatório"}
    tasks.add_task(run_render_and_webhook, payload)
    return {"status": "ACCEPTED", "task_id": payload.get("tubequant_task_id")}
