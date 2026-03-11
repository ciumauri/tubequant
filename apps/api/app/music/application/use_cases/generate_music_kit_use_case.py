"""
Use case: gera um kit de música em batch (várias faixas Suno) + descrição viral e SEO.
Orquestra SunoClient (várias create_task), domain (prompt, generate_viral_description, generate_seo_txt).
"""
import math
from typing import Any

from app.core.config import settings
from app.music.domain import (
    StyleConfig,
    build_suno_prompt,
    generate_viral_description,
    generate_seo_txt,
)
from app.music.infrastructure.suno_client import SunoClient, SunoAPIError


class GenerateMusicKitUseCase:
    """
    Gera um kit de canal de música: N faixas via Suno (cada tarefa = 2 faixas),
    YOUTUBE_READY.txt e SEO.txt.
    """

    def __init__(self, suno_client: SunoClient | None = None):
        self._client = suno_client or SunoClient(
            api_key=settings.suno_api_key or "",
            callback_url=settings.suno_callback_url or "https://example.com/suno-callback",
        )

    def execute(
        self,
        style_config: StyleConfig,
        *,
        num_tracks: int = 5,
        album_title: str = "Mix 2026",
        model: str = "V4",
    ) -> dict[str, Any]:
        """
        Cria várias tarefas Suno (cada uma retorna 2 faixas), aguarda conclusão,
        monta tracklist e gera descrição viral + SEO.
        Retorna: { tracks, youtube_ready_txt, seo_txt, task_ids }.
        """
        if not (self._client.api_key or "").strip():
            raise SunoAPIError("SUNO_API_KEY não configurada.")
        prompt = build_suno_prompt(style_config)
        # Cada tarefa Suno retorna 2 faixas
        num_tasks = max(1, math.ceil(num_tracks / 2))
        all_tracks: list[dict[str, Any]] = []
        task_ids: list[str] = []
        for i in range(num_tasks):
            title = f"{album_title} - Part {i + 1}" if num_tasks > 1 else album_title
            title = title.strip()[:80]
            task_id = self._client.create_task(
                prompt=prompt,
                instrumental=style_config.instrumental,
                model=model,
                title=title,
            )
            task_ids.append(task_id)
            info = self._client.wait_for_completion(task_id, max_wait_seconds=300, poll_interval=10)
            for t in info.get("suno_data") or []:
                all_tracks.append(t)
                if len(all_tracks) >= num_tracks:
                    break
            if len(all_tracks) >= num_tracks:
                break
        tracks = all_tracks[:num_tracks]
        style_name = (style_config.genre_base or "Mix").strip()
        youtube_ready_txt = generate_viral_description(
            tracks,
            album_title=album_title,
            style_name=style_name,
        )
        seo_txt = generate_seo_txt(album_title, style_name)
        return {
            "tracks": tracks,
            "youtube_ready_txt": youtube_ready_txt,
            "seo_txt": seo_txt,
            "task_ids": task_ids,
        }
