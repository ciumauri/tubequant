"""
Upload e leitura de narrações (MP3) no Cloudflare R2, alinhado a imagens/vídeos.

Chave: tubequant/{user_id}/narration/{rel_path}
rel_path = mesmo valor usado em GET /api/audio/download/{rel_path} (relativo a storage/audio).
"""

from __future__ import annotations

import logging
import os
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


def _normalize_rel_path(rel_path: str) -> Optional[str]:
    raw = (rel_path or "").strip().replace("\\", "/")
    if not raw or ".." in raw or raw.startswith("/"):
        return None
    parts = [p for p in raw.split("/") if p and p != "."]
    if not parts:
        return None
    for p in parts:
        if p == ".." or p.startswith(("/", "\\")):
            return None
    return "/".join(parts)


def narration_r2_key(user_id: Union[int, str], rel_path: str) -> Optional[str]:
    norm = _normalize_rel_path(rel_path)
    if not norm:
        return None
    return f"{STORAGE_PREFIX}/{str(user_id)}/narration/{norm}"


def save_narration_to_r2(
    local_file_path: str,
    user_id: Union[int, str],
    rel_path: str,
) -> bool:
    """
    Envia o MP3 para o R2. Não remove o ficheiro local (usar finalize_narration_storage após geração).
    Retorna True se o upload foi bem-sucedido.
    """
    if not _r2_configured():
        return False
    key = narration_r2_key(user_id, rel_path)
    if not key:
        logger.warning("save_narration_to_r2: rel_path inválido %r", rel_path)
        return False
    if not os.path.isfile(local_file_path):
        return False
    try:
        from boto3.s3.transfer import TransferConfig

        client = _get_r2_client()
        bucket = (settings.r2_bucket_name or "").strip()
        transfer_config = TransferConfig(
            multipart_threshold=8 * 1024 * 1024,
            max_concurrency=4,
            use_threads=True,
        )
        with open(local_file_path, "rb") as f:
            client.upload_fileobj(
                f,
                bucket,
                key,
                Config=transfer_config,
                ExtraArgs={"ContentType": "audio/mpeg"},
            )
        logger.info("Narração enviada ao R2 key=%s", key)
        return True
    except Exception as e:  # noqa: BLE001
        logger.warning("Falha ao enviar narração ao R2 (%s): %s", key, e)
        return False


def _rmdir_empty_parents_under_audio(start_dir: str, audio_root: str = "storage/audio") -> None:
    """Remove diretórios vazios a partir de start_dir até (exclusivo) audio_root."""
    root = os.path.abspath(audio_root)
    p = os.path.abspath(start_dir)
    while p.startswith(root):
        if os.path.normpath(p) == os.path.normpath(root):
            break
        if not os.path.isdir(p):
            p = os.path.dirname(p)
            continue
        try:
            if os.listdir(p):
                break
            os.rmdir(p)
        except OSError:
            break
        p = os.path.dirname(p)


def finalize_narration_storage(
    local_file_path: str,
    user_id: Union[int, str],
    rel_path: str,
) -> None:
    """
    Com R2 configurado: faz upload e, se tiver sucesso e narration_keep_local_after_r2_upload for False,
    remove o ficheiro local (fonte de verdade no bucket).
    Sem R2: não altera. Upload falhado: mantém o ficheiro local.
    """
    if not _r2_configured():
        return
    if not os.path.isfile(local_file_path):
        return
    if not save_narration_to_r2(local_file_path, user_id, rel_path):
        return
    if bool(getattr(settings, "narration_keep_local_after_r2_upload", False)):
        return
    try:
        parent = os.path.dirname(os.path.abspath(local_file_path))
        os.unlink(local_file_path)
        _rmdir_empty_parents_under_audio(parent)
    except OSError as e:
        logger.warning("Não foi possível remover narração local após R2: %s", e)


def get_narration_bytes_from_r2(user_id: Union[int, str], rel_path: str) -> Optional[bytes]:
    """Lê bytes do MP3 no R2 para o utilizador e rel_path dados."""
    if not _r2_configured():
        return None
    key = narration_r2_key(user_id, rel_path)
    if not key:
        return None
    try:
        client = _get_r2_client()
        bucket = (settings.r2_bucket_name or "").strip()
        resp = client.get_object(Bucket=bucket, Key=key)
        body = resp.get("Body")
        if body:
            return body.read()
    except Exception as e:  # noqa: BLE001
        logger.debug("Narração não encontrada no R2 (%s): %s", key, e)
    return None
