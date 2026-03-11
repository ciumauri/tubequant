"""
Storage de imagens geradas (thumb e cenas).
Suporta Cloudflare R2 (prioridade) ou filesystem local.
Serve via GET /api/llm/generated-image/{image_id}.
Estrutura: {base}/{user_id}/images/ (filesystem) ou {base}/{user_id}/images/{filename} (R2).
"""
import base64
import io
import logging
import os
import re
import uuid
from pathlib import Path
from typing import Optional

from app.core.config import settings

logger = logging.getLogger(__name__)

# Nome do arquivo: {user_id}_{prefix}_{uuid}.jpg (prefix = thumb | scene)
FILENAME_PATTERN = re.compile(r"^(\d+)_(thumb|scene)_([a-f0-9]{12})\.(jpg|jpeg|png)$")

# Prefixo base para organização (R2 e filesystem). Usar "tubequant" ou último segmento do path.
STORAGE_PREFIX = "tubequant"


def _r2_configured() -> bool:
    return bool(
        (settings.r2_account_id or "").strip()
        and (settings.r2_access_key_id or "").strip()
        and (settings.r2_secret_access_key or "").strip()
        and (settings.r2_bucket_name or "").strip()
    )


def _storage_dir() -> Optional[Path]:
    path = (settings.generated_images_storage_path or "").strip()
    if not path:
        return None
    expanded = os.path.expanduser(os.path.expandvars(path))
    p = Path(expanded).resolve()
    try:
        p.mkdir(parents=True, exist_ok=True)
        return p
    except OSError as e:
        logger.warning("Generated images storage dir not available: %s", e)
        return None


def _r2_key(user_id: int, filename: str, project_id: Optional[str] = None) -> str:
    """Chave no R2: tubequant/{user_id}/{project_id}/images/{filename}."""
    sub = (project_id or "default").strip() or "default"
    return f"{STORAGE_PREFIX}/{user_id}/{sub}/images/{filename}"


def _fs_path(base_dir: Path, user_id: int, filename: str, project_id: Optional[str] = None) -> Path:
    """Path no filesystem: {base}/{user_id}/{project_id}/images/{filename}."""
    sub = (project_id or "default").strip() or "default"
    return base_dir / str(user_id) / sub / "images" / filename


def _get_r2_client():
    """Cliente boto3 S3-compatible para Cloudflare R2."""
    import boto3
    account_id = (settings.r2_account_id or "").strip()
    return boto3.client(
        service_name="s3",
        endpoint_url=f"https://{account_id}.r2.cloudflarestorage.com",
        aws_access_key_id=(settings.r2_access_key_id or "").strip(),
        aws_secret_access_key=(settings.r2_secret_access_key or "").strip(),
        region_name="auto",
    )


def save_generated_image(
    image_bytes: bytes,
    user_id: int,
    prefix: str = "scene",
    *,
    extension: str = "jpg",
    project_id: Optional[str] = None,
) -> Optional[str]:
    """
    Salva bytes da imagem no storage (R2 ou filesystem).
    Estrutura: tubequant/{user_id}/{project_id}/images/{filename}.
    Retorna o image_id (nome do arquivo) para usar em download_url, ou None se storage desabilitado/falha.
    """
    safe_prefix = "thumb" if prefix == "thumb" else "scene"
    ext = "jpg" if extension.lower() in ("jpg", "jpeg") else "png"
    name = f"{user_id}_{safe_prefix}_{uuid.uuid4().hex[:12]}.{ext}"

    if _r2_configured():
        try:
            client = _get_r2_client()
            bucket = (settings.r2_bucket_name or "").strip()
            key = _r2_key(user_id, name, project_id)
            content_type = "image/jpeg" if ext in ("jpg", "jpeg") else "image/png"
            client.upload_fileobj(
                io.BytesIO(image_bytes),
                bucket,
                key,
                ExtraArgs={"ContentType": content_type},
            )
            return name
        except Exception as e:
            logger.warning("Failed to save generated image to R2 %s: %s", name, e)
            return None

    base_dir = _storage_dir()
    if not base_dir:
        return None
    path = _fs_path(base_dir, user_id, name, project_id)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(image_bytes)
        return name
    except OSError as e:
        logger.warning("Failed to save generated image %s: %s", name, e)
        return None


def data_url_to_bytes(data_url: str) -> tuple[bytes, str]:
    """Converte data URL em (bytes, extension). extension = jpg ou png."""
    if not data_url or not data_url.startswith("data:"):
        raise ValueError("Invalid data URL")
    header, b64 = data_url.split(",", 1)
    ext = "png" if "png" in header.lower() else "jpg"
    return base64.b64decode(b64), ext


def _find_r2_key(client, bucket: str, user_id: int, filename: str) -> Optional[str]:
    """Encontra a chave R2: tenta default primeiro, depois lista por prefixo do user."""
    key_default = _r2_key(user_id, filename, "default")
    try:
        client.head_object(Bucket=bucket, Key=key_default)
        return key_default
    except Exception:
        pass
    prefix = f"{STORAGE_PREFIX}/{user_id}/"
    try:
        paginator = client.get_paginator("list_objects_v2")
        for page in paginator.paginate(Bucket=bucket, Prefix=prefix):
            for obj in page.get("Contents") or []:
                k = obj.get("Key") or ""
                if k.endswith(f"/images/{filename}"):
                    return k
    except Exception:
        pass
    return None


def _find_r2_key_by_filename(client, bucket: str, user_id: int, filename: str) -> Optional[str]:
    """Busca chave R2 quando filename não segue o padrão user_id_prefix_uuid (ex: project_id_scene_uuid)."""
    prefix = f"{STORAGE_PREFIX}/{user_id}/"
    try:
        paginator = client.get_paginator("list_objects_v2")
        for page in paginator.paginate(Bucket=bucket, Prefix=prefix):
            for obj in page.get("Contents") or []:
                k = obj.get("Key") or ""
                if k.endswith(f"/images/{filename}"):
                    return k
    except Exception:
        pass
    return None


def get_generated_image_path(image_id: str, user_id: int, project_id: Optional[str] = None) -> Optional[Path]:
    """
    Retorna Path do arquivo (apenas filesystem). Para R2, retorna None.
    Use get_generated_image_content para obter bytes de qualquer backend.
    """
    base_dir = _storage_dir()
    if not base_dir:
        return None
    raw = (image_id or "").strip()
    if not raw or "/" in raw or "\\" in raw:
        return None
    m = FILENAME_PATTERN.match(raw)
    if not m:
        return None
    file_user_id = int(m.group(1))
    if file_user_id != user_id:
        return None
    # Tenta default, project_id (se informado), depois qualquer subdir
    for sub in ["default", project_id] if project_id else ["default"]:
        if sub:
            p = _fs_path(base_dir, user_id, raw, sub)
            if p.is_file():
                return p
    user_dir = base_dir / str(user_id)
    if user_dir.is_dir():
        for subdir in user_dir.iterdir():
            if subdir.is_dir():
                candidate = subdir / "images" / raw
                if candidate.is_file():
                    return candidate
    return None


def get_generated_image_content(image_id: str, user_id: int) -> Optional[tuple[bytes, str]]:
    """
    Retorna (bytes, media_type) da imagem, de R2 ou filesystem.
    media_type = "image/jpeg" ou "image/png".
    Retorna None se não encontrada ou não pertencer ao user.
    """
    raw = (image_id or "").strip()
    if not raw:
        return None
    # Rejeitar paths com barras (segurança)
    if "/" in raw or "\\" in raw:
        return None
    media_type = "image/png" if raw.lower().endswith(".png") else "image/jpeg"

    if _r2_configured():
        try:
            client = _get_r2_client()
            bucket = (settings.r2_bucket_name or "").strip()
            key = None
            m = FILENAME_PATTERN.match(raw)
            if m:
                file_user_id = int(m.group(1))
                if file_user_id == user_id:
                    key = _find_r2_key(client, bucket, user_id, raw)
            if not key:
                # Fallback: filename com formato alternativo (ex: project_id_scene_uuid)
                key = _find_r2_key_by_filename(client, bucket, user_id, raw)
            if not key:
                # Fallback: chave legada (flat)
                try:
                    client.head_object(Bucket=bucket, Key=raw)
                    key = raw
                except Exception:
                    pass
            if key:
                resp = client.get_object(Bucket=bucket, Key=key)
                body = resp.get("Body")
                if body:
                    return body.read(), media_type
        except Exception as e:
            logger.warning("Failed to get image from R2 %s: %s", raw, e)
        return None

    path = get_generated_image_path(image_id, user_id)
    if path and path.is_file():
        try:
            return path.read_bytes(), media_type
        except OSError:
            pass
    return None


def storage_available() -> bool:
    """True se R2 ou filesystem estiver configurado."""
    return _r2_configured() or _storage_dir() is not None
