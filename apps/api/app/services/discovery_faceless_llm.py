"""Classificação faceless via LLM interno (BYOK) + metadados YouTube Data API."""

from __future__ import annotations

import asyncio
import json
import logging
import re
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.llm_config import UserLLMConfig
from app.services.channel_model_service import get_channel_info, get_channel_top_videos
from app.utils.discovery_video_heuristics import classify_faceless_heuristic

logger = logging.getLogger(__name__)

_REQUEST_TYPE = "discovery_faceless_classification"
_MAX_DESC = 1200
_MAX_TITLES = 10


def resolve_discovery_llm_user_id(db: Session) -> str | None:
    """
    Utilizador cuja fila BYOK alimenta o job global.
    Ordem: DISCOVERY_FACELESS_LLM_USER_ID → primeira config BYOK ativa na base.
    """
    explicit = (getattr(settings, "discovery_faceless_llm_user_id", None) or "").strip()
    if explicit:
        return explicit
    row = (
        db.query(UserLLMConfig.user_id)
        .filter(UserLLMConfig.is_active.is_(True))
        .order_by(UserLLMConfig.sort_order.asc(), UserLLMConfig.created_at.asc())
        .limit(1)
        .first()
    )
    if row and row[0]:
        return str(row[0])
    return None


def _build_faceless_llm_prompt(
    *,
    channel_id: str,
    channel_title: str,
    description: str,
    topic_categories: list[str],
    sample_titles: list[str],
    cache_titles: list[str],
) -> str:
    titles = sample_titles or cache_titles
    titles = [t.strip() for t in titles if (t or "").strip()][: _MAX_TITLES]
    titles_block = "\n".join(f"- {t}" for t in titles) if titles else "(sem títulos)"
    topics = [t.strip() for t in (topic_categories or []) if (t or "").strip()]

    return (
        "Classifique se o canal YouTube é predominantemente FACELESS.\n\n"
        "FACELESS = conteúdo sem rosto recorrente do criador na câmera: narração, stock footage, "
        "animação 2D/3D, compilações, documentários com voz off, canais de curiosidades/história/finanças "
        "com marca abstrata (ex.: Kurzgesagt, Bright Side, canais de fatos).\n\n"
        "NÃO FACELESS = vlog diário, podcast com host visível, react com rosto, makeup, rotina pessoal, "
        "entrevistas, gaming com facecam, GRWM, 'meu dia', streamer.\n\n"
        f"channel_id: {channel_id}\n"
        f"channel_title: {channel_title or 'desconhecido'}\n"
        f"channel_description:\n{(description or '').strip()[:_MAX_DESC]}\n"
        f"topic_categories (YouTube/Wikipedia URLs): {topics}\n"
        f"sample_video_titles:\n{titles_block}\n\n"
        "Responda APENAS JSON compacto, sem markdown:\n"
        '{"is_faceless": true ou false, "confidence": 0.0-1.0, "rationale": "frase curta"}'
    )


def _parse_faceless_llm_response(content: str) -> bool | None:
    raw = (content or "").strip()
    if not raw:
        return None
    m = re.search(r"\{[\s\S]*\}", raw)
    if not m:
        return None
    try:
        data = json.loads(m.group(0))
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict):
        return None
    val = data.get("is_faceless")
    if isinstance(val, bool):
        return val
    if isinstance(val, str):
        low = val.strip().lower()
        if low in ("true", "yes", "1"):
            return True
        if low in ("false", "no", "0"):
            return False
    return None


async def fetch_channel_metadata_for_faceless(
    channel_id: str,
    *,
    api_key: str,
    max_videos: int = 10,
) -> dict[str, Any] | None:
    cid = (channel_id or "").strip()
    key = (api_key or "").strip()
    if not cid or not key or len(key) < 10:
        return None
    info = await get_channel_info(cid, key)
    videos = await get_channel_top_videos(
        cid,
        key,
        max_results=max(5, min(int(max_videos), 15)),
        published_after_days=365,
    )
    return {
        "channel_id": cid,
        "title": (info.get("title") or "").strip(),
        "description": (info.get("description") or "").strip(),
        "topic_categories": list(info.get("topic_categories") or []),
        "videos": videos or [],
    }


def classify_faceless_with_llm(
    db: Session,
    *,
    user_id: str,
    channel_id: str,
    metadata: dict[str, Any],
    cache_samples: list[tuple[str | None, str | None]] | None = None,
) -> bool | None:
    """Chama get_llm_service (BYOK) com metadados estruturados da Data API."""
    from app.api.llm import get_llm_service

    channel_title = (metadata.get("title") or "").strip()
    if not channel_title and cache_samples:
        for _, ct in cache_samples:
            if (ct or "").strip():
                channel_title = (ct or "").strip()
                break

    api_titles = [
        (v.get("title") or "").strip()
        for v in (metadata.get("videos") or [])
        if (v.get("title") or "").strip()
    ]
    cache_titles = [(t or "").strip() for t, _ in (cache_samples or []) if (t or "").strip()]

    for title, ct in (cache_samples or []):
        verdict = classify_faceless_heuristic(title, ct or channel_title)
        if verdict is False:
            return False
        if verdict is True:
            return True

    prompt = _build_faceless_llm_prompt(
        channel_id=channel_id,
        channel_title=channel_title,
        description=str(metadata.get("description") or ""),
        topic_categories=list(metadata.get("topic_categories") or []),
        sample_titles=api_titles,
        cache_titles=cache_titles,
    )
    try:
        llm = get_llm_service(db)
        result = llm.generate_content(
            user_id=str(user_id),
            prompt=prompt,
            request_type=_REQUEST_TYPE,
            max_tokens=120,
            temperature=0.1,
        )
        content = (result or {}).get("content") or ""
        return _parse_faceless_llm_response(content)
    except Exception as exc:
        logger.warning(
            "LLM faceless channel=%s user=%s falhou: %s",
            channel_id,
            user_id,
            str(exc)[:200],
        )
        return None


def fetch_and_classify_channel_faceless(
    db: Session,
    channel_id: str,
    *,
    cache_samples: list[tuple[str | None, str | None]] | None = None,
) -> bool | None:
    """Síncrono para Celery: Data API + LLM interno."""
    if not getattr(settings, "discovery_faceless_llm_enabled", True):
        return None
    user_id = resolve_discovery_llm_user_id(db)
    if not user_id:
        logger.warning("discovery faceless LLM: nenhum user_id BYOK disponível")
        return None
    api_key = (settings.youtube_api_key or "").strip()
    if not api_key or len(api_key) < 10:
        logger.warning("discovery faceless: YOUTUBE_API_KEY ausente")
        return None

    try:
        metadata = asyncio.run(
            fetch_channel_metadata_for_faceless(
                channel_id,
                api_key=api_key,
                max_videos=_MAX_TITLES,
            )
        )
    except Exception as exc:
        logger.warning("YouTube metadata channel=%s: %s", channel_id, exc)
        return None
    if not metadata:
        return None
    return classify_faceless_with_llm(
        db,
        user_id=user_id,
        channel_id=channel_id,
        metadata=metadata,
        cache_samples=cache_samples,
    )
