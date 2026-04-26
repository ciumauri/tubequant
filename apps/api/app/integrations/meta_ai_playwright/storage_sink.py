"""Persistência Meta AI → storage Tubequant (R2/filesystem)."""

from __future__ import annotations

import asyncio
from typing import Union

from app.services.generated_image_storage import save_generated_image
from app.services.generated_video_storage import save_generated_video_from_path


class TubequantMetaStorageSink:
    """Implementação de ``MetaStorageSink`` com ``save_generated_image`` / vídeo existentes."""

    async def save_image_bytes(
        self,
        data: bytes,
        *,
        user_id: str,
        project_id: str | None,
        content_type: str,
    ) -> str:
        ct = (content_type or "").lower()
        ext = "png" if "png" in ct else "jpg"
        uid: Union[int, str] = user_id
        if user_id.isdigit():
            uid = int(user_id)

        def _go() -> str | None:
            return save_generated_image(
                data,
                uid,
                "scene",
                extension=ext,
                project_id=project_id,
            )

        image_id = await asyncio.to_thread(_go)
        if not image_id:
            raise RuntimeError("save_generated_image returned None (R2/filesystem falhou?)")
        return image_id

    async def save_video_path(
        self,
        path: str,
        *,
        user_id: str,
        project_id: str | None,
    ) -> str:
        uid: Union[int, str] = user_id
        if user_id.isdigit():
            uid = int(user_id)

        def _go() -> str | None:
            return save_generated_video_from_path(
                path,
                uid,
                project_id=project_id,
            )

        vid = await asyncio.to_thread(_go)
        if not vid:
            raise RuntimeError("save_generated_video_from_path returned None")
        return vid
