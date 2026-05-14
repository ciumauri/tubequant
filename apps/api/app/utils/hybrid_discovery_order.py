"""
Ordem e ativação das fontes híbridas (Configuração > Dados Híbridos).

Usado por:
- GET /api/discovery/videos (outliers)
- ``SearchVideosLiveUseCase`` (Explorador / ``search-videos-live``)

Sem linha ``hybrid_config``: ordem legada API → yt-dlp → Playwright (raspagem HTML para os dois últimos).
"""
from __future__ import annotations

import json
import logging
from typing import Literal, Optional, Tuple

from sqlalchemy.orm import Session

from app.models.hybrid_config import HybridConfig
from app.models.user import User
from app.utils.youtube_api import get_user_youtube_api_key

logger = logging.getLogger(__name__)

DISCOVERY_SOURCE_NAMES = ("youtube_api", "ytdlp", "playwright")


def get_ordered_enabled_discovery_sources(db: Session, user: User) -> list[str]:
    """
    Lista fontes habilitadas ordenadas por ``priority`` (menor = mais cedo).
    Sem ``hybrid_config``: ordem legada ``youtube_api`` → ``ytdlp`` → ``playwright``.
    Com config mas todas desligadas: lista vazia.
    """
    row = db.query(HybridConfig).filter(HybridConfig.user_id == user.id).first()
    if not row:
        return list(DISCOVERY_SOURCE_NAMES)
    try:
        data = json.loads(row.config_json)
    except (json.JSONDecodeError, TypeError) as e:
        logger.warning("hybrid_config JSON inválido para user=%s: %s", user.id, e)
        return list(DISCOVERY_SOURCE_NAMES)

    items: list[tuple[int, str]] = []
    for name in DISCOVERY_SOURCE_NAMES:
        sec = data.get(name)
        if not isinstance(sec, dict):
            continue
        if not sec.get("enabled", False):
            continue
        pr = sec.get("priority")
        try:
            p = int(pr) if pr is not None else 10**6
        except (TypeError, ValueError):
            p = 10**6
        items.append((p, name))
    items.sort(key=lambda x: (x[0], DISCOVERY_SOURCE_NAMES.index(x[1])))
    return [n for _, n in items]


def get_resolved_youtube_data_api_key_for_discovery(
    db: Session, user: User
) -> Optional[Tuple[str, Literal["user", "server"]]]:
    """
    Chave Data API só se a fonte estiver permitida:
    - Sem linha ``hybrid_config``: igual ao legado (BYOK em híbridos + ``YOUTUBE_API_KEY``).
    - Com linha e ``youtube_api.enabled`` falso: nunca devolve chave (nem servidor).
    - Com linha e ``youtube_api.enabled`` verdadeiro: BYOK + fallback servidor.
    """
    row = db.query(HybridConfig).filter(HybridConfig.user_id == user.id).first()
    if row:
        try:
            data = json.loads(row.config_json)
        except (json.JSONDecodeError, TypeError):
            data = {}
        yt = data.get("youtube_api")
        if isinstance(yt, dict) and not yt.get("enabled", False):
            return None

    k = get_user_youtube_api_key(db, user)
    if k:
        return k, "user"
    from app.core.config import settings

    s = (settings.youtube_api_key or "").strip()
    if s and len(s) >= 10:
        return s, "server"
    return None


def discovery_upstream_empty(out: dict) -> bool:
    """
    True quando a fonte não trouxe candidatos brutos (vale tentar a próxima na ordem).
    Se ``raw_video_candidates`` > 0 mas filtros zeraram tudo, não avança de fonte.
    """
    meta = out.get("meta") or {}
    raw = meta.get("raw_video_candidates")
    if isinstance(raw, (int, float)):
        return raw <= 0
    tot = (out.get("pagination") or {}).get("total", 0)
    return tot == 0 and len(out.get("hits") or []) == 0
