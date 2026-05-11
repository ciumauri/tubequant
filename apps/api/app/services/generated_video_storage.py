"""
Storage de vídeos gerados (MP4).
Suporta Cloudflare R2 (prioridade) ou filesystem local.

Padrão similar ao storage de imagens geradas:
- R2 key: tubequant/{user_id}/{project_id}/videos/{filename}
- FS path: {base}/{user_id}/{project_id}/videos/{filename}
"""

from __future__ import annotations

import io
import logging
import os
import uuid
from pathlib import Path
from typing import Optional, Union

from app.core.config import settings

logger = logging.getLogger(__name__)

STORAGE_PREFIX = "tubequant"


def _r2_configured() -> bool:
    return bool(
        (settings.r2_account_id or "").strip()
        and (settings.r2_access_key_id or "").strip()
        and (settings.r2_secret_access_key or "").strip()
        and (settings.r2_bucket_name or "").strip()
    )


def _storage_dir() -> Optional[Path]:
    path = (settings.generated_videos_storage_path or "").strip()
    if not path:
        return None
    expanded = os.path.expanduser(os.path.expandvars(path))
    p = Path(expanded).resolve()
    try:
        p.mkdir(parents=True, exist_ok=True)
        return p
    except OSError as e:
        logger.warning("Generated videos storage dir not available: %s", e)
        return None


def _r2_key(user_id: Union[int, str], filename: str, project_id: Optional[str] = None) -> str:
    sub = (project_id or "default").strip() or "default"
    return f"{STORAGE_PREFIX}/{str(user_id)}/{sub}/videos/{filename}"


def _fs_path(base_dir: Path, user_id: Union[int, str], filename: str, project_id: Optional[str] = None) -> Path:
    sub = (project_id or "default").strip() or "default"
    return base_dir / str(user_id) / sub / "videos" / filename


def _get_r2_client():
    import boto3

    account_id = (settings.r2_account_id or "").strip()
    return boto3.client(
        service_name="s3",
        endpoint_url=f"https://{account_id}.r2.cloudflarestorage.com",
        aws_access_key_id=(settings.r2_access_key_id or "").strip(),
        aws_secret_access_key=(settings.r2_secret_access_key or "").strip(),
        region_name="auto",
    )


def storage_available() -> bool:
    return _r2_configured() or _storage_dir() is not None


def save_generated_video_from_path(
    video_path: str,
    user_id: Union[int, str],
    *,
    project_id: Optional[str] = None,
) -> Optional[str]:
    """
    Salva o MP4 no storage: sempre em disco local se GENERATED_VIDEOS_STORAGE_PATH
    estiver definido; além disso envia para R2 se estiver configurado.
    Retorna o `video_id` (filename) para download via endpoint do TubeQuant.
    """
    uid_str = str(user_id)
    name = f"{uid_str}_video_{uuid.uuid4().hex[:12]}.mp4"
    saved = False

    # 1) Sempre salvar localmente quando o path estiver definido (dev: ./generated_videos)
    base_dir = _storage_dir()
    if base_dir:
        out_path = _fs_path(base_dir, uid_str, name, project_id)
        try:
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_bytes(Path(video_path).read_bytes())
            saved = True
        except OSError as e:
            logger.warning("Failed to save generated video to filesystem %s: %s", name, e)

    # 2) Se R2 estiver configurado, também enviar para a nuvem
    if _r2_configured():
        try:
            from boto3.s3.transfer import TransferConfig

            client = _get_r2_client()
            bucket = (settings.r2_bucket_name or "").strip()
            key = _r2_key(uid_str, name, project_id)
            transfer_config = TransferConfig(
                multipart_threshold=8 * 1024 * 1024,
                max_concurrency=4,
                use_threads=True,
            )
            with open(video_path, "rb") as f:
                client.upload_fileobj(
                    f,
                    bucket,
                    key,
                    Config=transfer_config,
                    ExtraArgs={"ContentType": "video/mp4"},
                )
            saved = True
        except Exception as e:  # noqa: BLE001
            logger.warning("Failed to save generated video to R2 %s: %s", name, e)

    return name if saved else None


def get_r2_object_bytes_by_key(key: str) -> Optional[bytes]:
    """
    Lê bytes de uma chave R2 sob o prefixo ``tubequant/`` (segurança básica contra path traversal).

    Usado pelo RenderAssetFetcher para URIs ``r2://tubequant/...`` (vídeo, áudio ou outros assets).
    """
    k = (key or "").strip().lstrip("/")
    if not k or ".." in k.split("/"):
        return None
    if not k.startswith(f"{STORAGE_PREFIX}/"):
        return None
    if not _r2_configured():
        return None
    try:
        client = _get_r2_client()
        bucket = (settings.r2_bucket_name or "").strip()
        obj = client.get_object(Bucket=bucket, Key=k)
        body = obj.get("Body")
        if body:
            return body.read()
    except Exception as e:  # noqa: BLE001
        logger.debug("get_r2_object_bytes_by_key falhou key=%s: %s", k, e)
    return None


def get_generated_video_content(video_id: str, user_id: Union[int, str]) -> Optional[tuple[bytes, str]]:
    """
    Retorna (bytes, media_type) do vídeo (MP4), de R2 ou filesystem.
    Requer que `video_id` pertença ao user (prefixo user_id_).
    """

    raw = (video_id or "").strip()
    if not raw or "/" in raw or "\\" in raw:
        return None

    uid_str = str(user_id)
    if not raw.startswith(uid_str) and not raw.startswith(uid_str.lower()):
        return None

    if _r2_configured():
        try:
            client = _get_r2_client()
            bucket = (settings.r2_bucket_name or "").strip()
            # Tenta default primeiro e, se não achar, busca por prefixo do user
            key_default = _r2_key(uid_str, raw, "default")
            try:
                obj = client.get_object(Bucket=bucket, Key=key_default)
                return (obj["Body"].read(), "video/mp4")
            except Exception:
                pass

            prefix = f"{STORAGE_PREFIX}/{uid_str}/"
            paginator = client.get_paginator("list_objects_v2")
            for page in paginator.paginate(Bucket=bucket, Prefix=prefix):
                for obj_meta in page.get("Contents") or []:
                    k = obj_meta.get("Key") or ""
                    if k.endswith(f"/videos/{raw}"):
                        obj = client.get_object(Bucket=bucket, Key=k)
                        return (obj["Body"].read(), "video/mp4")
        except Exception as e:  # noqa: BLE001
            logger.warning("Failed to get video from R2 %s: %s", raw, e)

    base_dir = _storage_dir()
    if base_dir:
        # Tenta default e depois qualquer subdir do user
        for sub in ["default"]:
            p = _fs_path(base_dir, uid_str, raw, sub)
            if p.is_file():
                return (p.read_bytes(), "video/mp4")
        user_dir = base_dir / uid_str
        if user_dir.is_dir():
            for subdir in user_dir.iterdir():
                candidate = subdir / "videos" / raw
                if candidate.is_file():
                    return (candidate.read_bytes(), "video/mp4")

    return None


def delete_generated_video(video_id: str, user_id: Union[int, str]) -> bool:
    """
    Remove o MP4 do R2 e/ou filesystem. O nome deve começar com user_id (mesma regra que get).
    """
    raw = (video_id or "").strip()
    if not raw or "/" in raw or "\\" in raw:
        return False
    uid_str = str(user_id)
    if not raw.startswith(uid_str) and not raw.startswith(uid_str.lower()):
        return False

    deleted = False

    if _r2_configured():
        try:
            client = _get_r2_client()
            bucket = (settings.r2_bucket_name or "").strip()
            prefix = f"{STORAGE_PREFIX}/{uid_str}/"
            paginator = client.get_paginator("list_objects_v2")
            for page in paginator.paginate(Bucket=bucket, Prefix=prefix):
                for obj in page.get("Contents") or []:
                    k = obj.get("Key") or ""
                    if k.endswith(f"/videos/{raw}"):
                        client.delete_object(Bucket=bucket, Key=k)
                        deleted = True
        except Exception as e:  # noqa: BLE001
            logger.warning("Failed to delete video from R2 %s: %s", raw, e)

    base_dir = _storage_dir()
    if base_dir:
        user_dir = base_dir / uid_str
        if user_dir.is_dir():
            for subdir in user_dir.iterdir():
                if not subdir.is_dir():
                    continue
                candidate = subdir / "videos" / raw
                if candidate.is_file():
                    try:
                        candidate.unlink()
                        deleted = True
                    except OSError as e:
                        logger.warning("Failed to delete video file %s: %s", candidate, e)

    return deleted

