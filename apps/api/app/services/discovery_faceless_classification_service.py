"""Classificação faceless persistida no índice discovery (heurística + PicoClaw)."""

from __future__ import annotations

import json
import logging
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import settings
from app.repositories.youtube_video_discovery_cache_repository import (
    YoutubeVideoDiscoveryCacheRepository,
)
from app.services.picoclaw_retention_service import run_picoclaw_agent_prompt
from app.utils.discovery_video_heuristics import classify_faceless_heuristic

logger = logging.getLogger(__name__)

_CHANNEL_SAMPLE_VIDEOS = 8


def _build_faceless_picoclaw_prompt(
    *,
    channel_id: str,
    channel_title: str | None,
    samples: list[dict[str, str | None]],
) -> str:
    channel_url = f"https://www.youtube.com/channel/{channel_id}"
    lines = []
    for i, s in enumerate(samples[:_CHANNEL_SAMPLE_VIDEOS], 1):
        lines.append(
            f"{i}. video_id={s.get('video_id')} title={s.get('title')!r} "
            f"thumb={s.get('thumbnail_url') or 'n/a'}"
        )
    sample_block = "\n".join(lines) if lines else "(sem amostras no índice)"

    return f"""
Você classifica se um canal YouTube é predominantemente **faceless** (sem rosto do criador
na frente da câmera: narração, stock footage, animação, compilações, documentários com voz off).

Canal: {channel_url}
Nome no índice: {(channel_title or '').strip() or 'desconhecido'}

Amostras recentes no nosso índice:
{sample_block}

INSTRUÇÕES:
- Pode usar web_fetch na página do canal e nas thumbnails listadas para inferir o padrão visual.
- **Faceless** = não há rosto humano recorrente do host; voz off / animação / b-roll dominam.
- **Não faceless** = vlog, podcast com rosto, react com host, makeup, rotina pessoal, entrevistas.
- Marcas abstratas (ex.: Kurzgesagt, Bright Side) podem ser faceless mesmo sem a palavra "facts".
- Resposta: um único JSON válido, sem markdown:
{{"channel_id": "{channel_id}", "is_faceless": true ou false, "confidence": 0.0-1.0, "rationale": "..."}}
""".strip()


def _parse_picoclaw_faceless_payload(payload: dict[str, Any], channel_id: str) -> bool | None:
    if "is_faceless" not in payload:
        return None
    raw = payload.get("is_faceless")
    if isinstance(raw, bool):
        return raw
    if isinstance(raw, str):
        low = raw.strip().lower()
        if low in ("true", "yes", "1"):
            return True
        if low in ("false", "no", "0"):
            return False
    return None


class DiscoveryFacelessClassificationService:
    def __init__(self, db: Session):
        self._db = db
        self._repo = YoutubeVideoDiscoveryCacheRepository(db)

    def apply_heuristic_for_channels(self, channel_ids: list[str]) -> int:
        """Classificação síncrona na ingestão (True/False); NULL permanece ambíguo."""
        updated = 0
        for cid in channel_ids:
            cid = (cid or "").strip()
            if not cid:
                continue
            if self._repo.channel_has_faceless_set(cid):
                continue
            samples = self._repo.list_channel_sample_rows(cid, limit=_CHANNEL_SAMPLE_VIDEOS)
            if not samples:
                continue
            verdict: bool | None = None
            for row in samples:
                v = classify_faceless_heuristic(row.title, row.channel_title)
                if v is False:
                    verdict = False
                    break
                if v is True:
                    verdict = True
            if verdict is None:
                continue
            n = self._repo.set_channel_faceless(cid, verdict)
            updated += n
        if updated:
            self._db.commit()
        return updated

    def classify_channel_via_picoclaw(self, channel_id: str) -> bool | None:
        cid = (channel_id or "").strip()
        if not cid:
            return None
        samples = self._repo.list_channel_sample_rows(cid, limit=_CHANNEL_SAMPLE_VIDEOS)
        channel_title = samples[0].channel_title if samples else None
        prompt = _build_faceless_picoclaw_prompt(
            channel_id=cid,
            channel_title=channel_title,
            samples=[
                {
                    "video_id": r.video_id,
                    "title": r.title,
                    "thumbnail_url": r.thumbnail_url,
                }
                for r in samples
            ],
        )
        timeout = int(getattr(settings, "discovery_faceless_picoclaw_timeout_sec", 120) or 120)
        result = run_picoclaw_agent_prompt(prompt, timeout_sec=timeout)
        if not result.ok or not result.payload:
            logger.warning(
                "PicoClaw faceless channel=%s reason=%s msg=%s",
                cid,
                result.reason,
                (result.message or "")[:200],
            )
            return None
        verdict = _parse_picoclaw_faceless_payload(result.payload, cid)
        if verdict is None:
            logger.warning(
                "PicoClaw faceless channel=%s payload inválido: %s",
                cid,
                json.dumps(result.payload)[:300],
            )
            return None
        self._repo.set_channel_faceless(cid, verdict)
        self._db.commit()
        return verdict

    def run_batch(
        self,
        *,
        heuristic_limit: int = 500,
        picoclaw_limit: int | None = None,
    ) -> dict[str, Any]:
        """
        1) Heurística em canais pendentes (NULL).
        2) PicoClaw nos canais ainda NULL (prioriza outliers).
        """
        picoclaw_limit = int(
            picoclaw_limit
            if picoclaw_limit is not None
            else getattr(settings, "discovery_faceless_picoclaw_batch_per_run", 15) or 15
        )
        pending = self._repo.list_channel_ids_pending_faceless(limit=heuristic_limit)
        heuristic_videos = self.apply_heuristic_for_channels(pending)
        heuristic_channels = len(pending) if heuristic_videos else 0

        picoclaw_ok = 0
        picoclaw_skip = 0
        if getattr(settings, "discovery_faceless_picoclaw_enabled", True):
            for cid in self._repo.list_channel_ids_pending_faceless(
                limit=picoclaw_limit,
                prioritize_outliers=True,
            ):
                v = self.classify_channel_via_picoclaw(cid)
                if v is None:
                    picoclaw_skip += 1
                else:
                    picoclaw_ok += 1

        unclassified = self._repo.count_unclassified_faceless()
        return {
            "ok": True,
            "heuristic_channels": heuristic_channels,
            "heuristic_videos_updated": heuristic_videos,
            "picoclaw_classified": picoclaw_ok,
            "picoclaw_skipped": picoclaw_skip,
            "unclassified_channels_remaining": unclassified,
        }


def classify_faceless_after_discovery_upsert(db: Session, channel_ids: list[str]) -> None:
    """Hook pós-upsert da busca live / warm — só heurística (rápido)."""
    if not channel_ids:
        return
    try:
        DiscoveryFacelessClassificationService(db).apply_heuristic_for_channels(channel_ids)
    except Exception as exc:
        logger.warning("faceless heuristic pós-ingestão falhou: %s", exc)
