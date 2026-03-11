"""
Storage de imagens geradas (thumb e cenas).
Suporta Cloudflare R2 (prioridade) ou filesystem local.
Serve via GET /api/llm/generated-image/{image_id}.
"""
import base64
import io
import logging
import re
import uuid
from pathlib import Path
from typing import Optional

from app.core.config import settings

logger = logging.getLogger(__name__)

# Nome do arquivo: {user_id}_{prefix}_{uuid}.jpg (prefix = thumb | scene)
FILENAME_PATTERN = re.compile(r"^(\d+)_(thumb|scene)_([a-f0-9]{12})\.(jpg|jpeg|png)$")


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
    p = Path(path).resolve()
    try:
        p.mkdir(parents=True, exist_ok=True)
        return p
    except OSError as e:
        logger.warning("Generated images storage dir not available: %s", e)
        return None


def _get_s3_client():
    """Cliente boto3 S3-compatible (R2, Tebi, AWS S3)."""
    import boto3
    # S3 genérico tem prioridade
    if (settings.s3_endpoint_url or "").strip():
        return boto3.client(
            service_name="s3",
            endpoint_url=(settings.s3_endpoint_url or "").strip(),
            aws_access_key_id=(settings.s3_access_key_id or "").strip(),
            aws_secret_access_key=(settings.s3_secret_access_key or "").strip(),
            region_name=(settings.s3_region or "auto").strip() or "auto",
        )
    # R2: endpoint a partir do account_id
    account_id = (settings.r2_account_id or "").strip()
    return boto3.client(
        service_name="s3",
        endpoint_url=f"https://{account_id}.r2.cloudflarestorage.com",
        aws_access_key_id=(settings.r2_access_key_id or "").strip(),
        aws_secret_access_key=(settings.r2_secret_access_key or "").strip(),
        region_name="auto",
    )


def _get_s3_bucket() -> str:
    if (settings.s3_bucket_name or "").strip():
        return (settings.s3_bucket_name or "").strip()
    return (settings.r2_bucket_name or "").strip()


def save_generated_image(
    image_bytes: bytes,
    user_id: int,
    prefix: str = "scene",
    *,
    extension: str = "jpg",
) -> Optional[str]:
    """
    Salva bytes da imagem no storage (R2 ou filesystem).
    Retorna o image_id (nome do arquivo) para usar em download_url, ou None se storage desabilitado/falha.
    """
    safe_prefix = "thumb" if prefix == "thumb" else "scene"
    ext = "jpg" if extension.lower() in ("jpg", "jpeg") else "png"
    name = f"{user_id}_{safe_prefix}_{uuid.uuid4().hex[:12]}.{ext}"

    if _r2_configured():
        try:
            client = _get_r2_client()
            bucket = (settings.r2_bucket_name or "").strip()
            client.upload_fileobj(
                io.BytesIO(image_bytes),
                bucket,
                name,
                ExtraArgs={"ContentType": f"image/{ext}"},
            )
            return name
        except Exception as e:
            logger.warning("Failed to save generated image to R2 %s: %s", name, e)
            return None

    base_dir = _storage_dir()
    if not base_dir:
        return None
    path = base_dir / name
    try:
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


def get_generated_image_path(image_id: str, user_id: int) -> Optional[Path]:
    """
    Retorna Path do arquivo (apenas filesystem). Para R2, retorna None.
    Use get_generated_image_content para obter bytes de qualquer backend.
    """
    base_dir = _storage_dir()
    if not base_dir:
        return None
    if not image_id or "/" in image_id or "\\" in image_id:
        return None
    m = FILENAME_PATTERN.match(image_id.strip())
    if not m:
        return None
    file_user_id = int(m.group(1))
    if file_user_id != user_id:
        return None
    path = base_dir / image_id.strip()
    if not path.is_file():
        return None
    return path


def get_generated_image_content(image_id: str, user_id: int) -> Optional[tuple[bytes, str]]:
    """
    Retorna (bytes, media_type) da imagem, de R2 ou filesystem.
    media_type = "image/jpeg" ou "image/png".
    Retorna None se não encontrada ou não pertencer ao user.
    """
    if not image_id or "/" in image_id or "\\" in image_id:
        return None
    m = FILENAME_PATTERN.match(image_id.strip())
    if not m:
        return None
    file_user_id = int(m.group(1))
    if file_user_id != user_id:
        return None
    key = image_id.strip()
    media_type = "image/png" if key.lower().endswith(".png") else "image/jpeg"

    if _r2_configured():
        try:
            client = _get_r2_client()
            bucket = (settings.r2_bucket_name or "").strip()
            resp = client.get_object(Bucket=bucket, Key=key)
            body = resp.get("Body")
            if body:
                return body.read(), media_type
        except Exception as e:
            logger.warning("Failed to get image from R2 %s: %s", key, e)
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
