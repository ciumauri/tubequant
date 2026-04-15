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
from typing import Optional, Union

from app.core.config import settings

logger = logging.getLogger(__name__)

# Alinhado a app.video.infrastructure.moviepy_video_builder.RESOLUTION_MAP (+ orientação).
_VIDEO_RES_LANDSCAPE: dict[str, tuple[int, int]] = {
    "full-hd": (1920, 1080),
    "hd": (1280, 720),
    "sd": (640, 480),
}


def video_frame_pixel_size(
    video_resolution: str,
    aspect_ratio: str,
) -> Optional[tuple[int, int]]:
    """
    Devolve (largura, altura) em pixels para o frame de vídeo final, conforme resolução do grupo
    e proporção pedida ao gerador (16:9 landscape, 9:16 portrait, 1:1).
    """
    key = (video_resolution or "").strip().lower()
    if key not in _VIDEO_RES_LANDSCAPE:
        return None
    lw, lh = _VIDEO_RES_LANDSCAPE[key]
    ar = (aspect_ratio or "16:9").strip().replace(" ", "").lower()
    if ar in ("9:16", "9/16", "portrait"):
        return (lh, lw)
    if ar in ("1:1", "1 / 1", "square"):
        side = min(lw, lh)
        return (side, side)
    # 16:9 e desconhecidos
    return (lw, lh)


def normalize_scene_image_bytes_for_video(
    image_bytes: bytes,
    width: int,
    height: int,
    *,
    extension_hint: str = "jpg",
) -> tuple[bytes, str]:
    """
    Redimensiona para (width, height) exactos antes de upload R2/filesystem.
    Se já estiver nesse tamanho, devolve os bytes originais (evita recompressão).
    """
    from PIL import Image

    if width <= 0 or height <= 0:
        return image_bytes, "jpg" if extension_hint.lower() in ("jpg", "jpeg") else "png"

    im = Image.open(io.BytesIO(image_bytes))
    w0, h0 = im.size
    if w0 == width and h0 == height:
        ext = "jpg" if extension_hint.lower() in ("jpg", "jpeg") else "png"
        return image_bytes, ext

    im = im.convert("RGB")
    im = im.resize((width, height), Image.Resampling.LANCZOS)
    out = io.BytesIO()
    im.save(out, format="JPEG", quality=92, optimize=True)
    return out.getvalue(), "jpg"

# Nome do arquivo: {user_id}_{prefix}_{uuid}.jpg (prefix = thumb | scene)
# user_id pode ser int (legado) ou UUID string
FILENAME_PATTERN = re.compile(r"^(\d+)_(thumb|scene)_([a-f0-9]{12})\.(jpg|jpeg|png)$", re.IGNORECASE)
FILENAME_PATTERN_UUID = re.compile(
    r"^([a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12})_(thumb|scene)_([a-f0-9]{12})\.(jpg|jpeg|png)$",
    re.IGNORECASE,
)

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


def _r2_key(user_id: Union[int, str], filename: str, project_id: Optional[str] = None) -> str:
    """Chave no R2: tubequant/{user_id}/{project_id}/images/{filename}."""
    sub = (project_id or "default").strip() or "default"
    return f"{STORAGE_PREFIX}/{str(user_id)}/{sub}/images/{filename}"


def _fs_path(base_dir: Path, user_id: Union[int, str], filename: str, project_id: Optional[str] = None) -> Path:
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
    user_id: Union[int, str],
    prefix: str = "scene",
    *,
    extension: str = "jpg",
    project_id: Optional[str] = None,
) -> Optional[str]:
    """
    Salva bytes da imagem no storage (R2 ou filesystem).
    Estrutura: tubequant/{user_id}/{project_id}/images/{filename}.
    user_id pode ser int ou UUID (str). Retorna o image_id (nome do arquivo) para download_url.
    """
    safe_prefix = "thumb" if prefix == "thumb" else "scene"
    ext = "jpg" if extension.lower() in ("jpg", "jpeg") else "png"
    uid_str = str(user_id)
    name = f"{uid_str}_{safe_prefix}_{uuid.uuid4().hex[:12]}.{ext}"

    if _r2_configured():
        try:
            client = _get_r2_client()
            bucket = (settings.r2_bucket_name or "").strip()
            key = _r2_key(uid_str, name, project_id)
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
    path = _fs_path(base_dir, uid_str, name, project_id)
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


def _find_r2_key(client, bucket: str, user_id: Union[int, str], filename: str) -> Optional[str]:
    """Encontra a chave R2: tenta default primeiro, depois lista por prefixo do user."""
    key_default = _r2_key(user_id, filename, "default")
    try:
        client.head_object(Bucket=bucket, Key=key_default)
        return key_default
    except Exception:
        pass
    prefix = f"{STORAGE_PREFIX}/{str(user_id)}/"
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


def _find_r2_key_by_filename(client, bucket: str, user_id: Union[int, str], filename: str) -> Optional[str]:
    """Busca chave R2 quando filename não segue o padrão user_id_prefix_uuid (ex: project_id_scene_uuid)."""
    prefix = f"{STORAGE_PREFIX}/{str(user_id)}/"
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


def get_generated_image_path(
    image_id: str, user_id: Union[int, str], project_id: Optional[str] = None
) -> Optional[Path]:
    """
    Retorna Path do arquivo (apenas filesystem). Para R2, retorna None.
    user_id pode ser int ou UUID (str). Use get_generated_image_content para obter bytes de qualquer backend.
    """
    base_dir = _storage_dir()
    if not base_dir:
        return None
    raw = (image_id or "").strip()
    if not raw or "/" in raw or "\\" in raw:
        return None
    uid_str = str(user_id)
    file_user_id = None
    m = FILENAME_PATTERN.match(raw)
    if m:
        file_user_id = str(m.group(1))
    if file_user_id is None:
        m_uuid = FILENAME_PATTERN_UUID.match(raw)
        if m_uuid:
            file_user_id = m_uuid.group(1).lower()
    if file_user_id is None:
        return None
    if file_user_id != uid_str and file_user_id != uid_str.lower():
        return None
    # Tenta default, project_id (se informado), depois qualquer subdir
    for sub in ["default", project_id] if project_id else ["default"]:
        if sub:
            p = _fs_path(base_dir, uid_str, raw, sub)
            if p.is_file():
                return p
    user_dir = base_dir / uid_str
    if user_dir.is_dir():
        for subdir in user_dir.iterdir():
            if subdir.is_dir():
                candidate = subdir / "images" / raw
                if candidate.is_file():
                    return candidate
    return None


def get_generated_image_content(image_id: str, user_id: Union[int, str]) -> Optional[tuple[bytes, str]]:
    """
    Retorna (bytes, media_type) da imagem, de R2 ou filesystem.
    media_type = "image/jpeg" ou "image/png". user_id pode ser int ou UUID (str).
    Retorna None se não encontrada ou não pertencer ao user.
    """
    raw = (image_id or "").strip()
    if not raw:
        return None
    # Rejeitar paths com barras (segurança)
    if "/" in raw or "\\" in raw:
        return None
    media_type = "image/png" if raw.lower().endswith(".png") else "image/jpeg"
    uid_str = str(user_id)

    if _r2_configured():
        try:
            client = _get_r2_client()
            bucket = (settings.r2_bucket_name or "").strip()
            key = None
            m = FILENAME_PATTERN.match(raw)
            if m:
                file_user_id = m.group(1)
                if file_user_id == uid_str or (
                    file_user_id.isdigit() and isinstance(user_id, int) and int(file_user_id) == user_id
                ):
                    key = _find_r2_key(client, bucket, user_id, raw)
            if not key:
                m_uuid = FILENAME_PATTERN_UUID.match(raw)
                if m_uuid and m_uuid.group(1).lower() == uid_str.lower():
                    key = _find_r2_key(client, bucket, user_id, raw)
            if not key:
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


def _image_id_owned_by_user(raw: str, user_id: Union[int, str]) -> bool:
    uid_str = str(user_id)
    m = FILENAME_PATTERN.match(raw)
    if m:
        fu = m.group(1)
        if fu == uid_str:
            return True
        if fu.isdigit() and uid_str.isdigit() and int(fu) == int(uid_str):
            return True
        return False
    m_uuid = FILENAME_PATTERN_UUID.match(raw)
    if m_uuid:
        return m_uuid.group(1).lower() == uid_str.lower()
    return False


def delete_generated_image(image_id: str, user_id: Union[int, str]) -> bool:
    """
    Remove a imagem do R2 (todas as chaves sob o utilizador que terminam em /images/{filename})
    e/ou do filesystem. Retorna True se apagou pelo menos uma cópia.
    """
    raw = (image_id or "").strip()
    if not raw or "/" in raw or "\\" in raw:
        return False
    if not _image_id_owned_by_user(raw, user_id):
        return False

    deleted = False
    uid_str = str(user_id)

    if _r2_configured():
        try:
            client = _get_r2_client()
            bucket = (settings.r2_bucket_name or "").strip()
            prefix = f"{STORAGE_PREFIX}/{uid_str}/"
            paginator = client.get_paginator("list_objects_v2")
            for page in paginator.paginate(Bucket=bucket, Prefix=prefix):
                for obj in page.get("Contents") or []:
                    k = obj.get("Key") or ""
                    if k.endswith(f"/images/{raw}"):
                        client.delete_object(Bucket=bucket, Key=k)
                        deleted = True
        except Exception as e:  # noqa: BLE001
            logger.warning("Failed to delete image from R2 %s: %s", raw, e)

    base_dir = _storage_dir()
    if base_dir:
        user_dir = base_dir / uid_str
        if user_dir.is_dir():
            for subdir in user_dir.iterdir():
                if not subdir.is_dir():
                    continue
                candidate = subdir / "images" / raw
                if candidate.is_file():
                    try:
                        candidate.unlink()
                        deleted = True
                    except OSError as e:
                        logger.warning("Failed to delete image file %s: %s", candidate, e)

    return deleted


def storage_available() -> bool:
    """True se R2 ou filesystem estiver configurado."""
    return _r2_configured() or _storage_dir() is not None


def log_generated_images_backend_on_startup() -> None:
    """
    Uma linha no startup para evitar confusão: R2 e disco são backends distintos.
    Apagar o bucket R2 não remove ficheiros em GENERATED_IMAGES_STORAGE_PATH.
    """
    if _r2_configured():
        bucket = (settings.r2_bucket_name or "").strip() or "?"
        logger.info(
            "Imagens geradas: R2 ativo (bucket=%s). GET /api/llm/generated-image lê só do R2; "
            "ficheiros em GENERATED_IMAGES_STORAGE_PATH não são usados para esse GET.",
            bucket,
        )
        return
    base = _storage_dir()
    if base:
        logger.info(
            "Imagens geradas: R2 não configurado — GET /api/llm/generated-image lê só do disco: %s. "
            "Isto é independente do bucket R2; apagar o bucket não apaga esta pasta.",
            base,
        )
    else:
        logger.info(
            "Imagens geradas: sem R2 e sem GENERATED_IMAGES_STORAGE_PATH — "
            "não há persistência em nuvem/disco (só data URL na resposta, se aplicável)."
        )
