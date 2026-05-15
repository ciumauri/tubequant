"""Job: ingestão em massa do índice global (varredura recente por região ISO do YouTube)."""

from __future__ import annotations

import logging
import time
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import settings
from app.pro.application.use_cases.search_videos_live import SearchVideosLiveUseCase

logger = logging.getLogger(__name__)

# Lista longa de mercados YouTube (ISO alpha-2). Sobrescreve com DISCOVERY_CACHE_WARM_REGIONS no .env.
_FALLBACK_ISO_REGIONS = (
    "US,CA,MX,BR,AR,CO,CL,PE,UY,GT,SV,HN,NI,CR,PA,DO,EC,JM,TT,PY,BO,CU,PR,"
    "GB,DE,FR,ES,IT,NL,BE,PT,IE,PL,CZ,AT,CH,SE,NO,DK,FI,HU,GR,RO,BG,SK,SI,"
    "LT,LV,EE,IS,LU,JE,GG,MC,AD,SM,RU,UA,HR,RS,BA,ME,MD,BY,AL,MK,CY,MT,GE,AM,AZ,"
    "JP,KR,TW,HK,SG,MY,ID,TH,VN,PH,IN,BD,KH,NP,LK,MM,MV,MN,JO,QA,KW,BH,IQ,"
    "OM,LB,PK,UZ,KZ,NZ,AU,FJ,PG,SA,AE,IL,"
    "EG,MA,DZ,TN,LY,NG,KE,GH,ZA,UG,ZM,ZW,RW,ET,SN,CI,CM,MU,TR,RE"
)


def _parse_regions_csv(raw: str) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for part in raw.replace(";", ",").split(","):
        c = part.strip().upper()
        if len(c) != 2 or not c.isalpha():
            continue
        if c in seen:
            continue
        seen.add(c)
        out.append(c)
    return out


class RunWarmDiscoveryCacheRegionsUseCase:
    """
    Para cada região: ``SearchVideosLiveUseCase`` com ``recent_scan=True`` (seed “a” ampla),
    sem utilizador (fonte típica yt-dlp/playwright + chave opcional se configurada noutro fluxo).
    Preenche ``youtube_video_discovery_cache`` até ``max_rows`` por região (herdado do aggregate).
    """

    def __init__(self, db: Session):
        self._db = db

    def execute(
        self,
        *,
        regions: list[str] | None = None,
        limit_per_region: int | None = None,
        sleep_sec: float | None = None,
        outliers_only: bool | None = None,
    ) -> dict[str, Any]:
        cfg_regions = (settings.discovery_cache_warm_regions or "").strip()
        csv = cfg_regions if cfg_regions else _FALLBACK_ISO_REGIONS
        regs = _parse_regions_csv(",".join(regions)) if regions else _parse_regions_csv(csv)
        lim = int(limit_per_region if limit_per_region is not None else settings.discovery_cache_warm_limit_per_region)
        lim = max(1, min(lim, 50))
        pause = float(sleep_sec if sleep_sec is not None else settings.discovery_cache_warm_sleep_sec)
        outlier_gate = (
            settings.discovery_cache_warm_outliers_only if outliers_only is None else outliers_only
        )

        if not regs:
            return {"ok": True, "regions": 0, "inserted_estimate": 0, "errors": [], "message": "lista de regiões vazia"}

        uc = SearchVideosLiveUseCase(self._db)
        errors: list[str] = []
        total_videos_seen = 0
        for iso in regs:
            try:
                res = uc.execute(
                    query="",
                    country=iso,
                    limit=lim,
                    launch_id=None,
                    user_id=None,
                    continuation=None,
                    search_type=None,
                    min_views=None,
                    max_views=None,
                    date_range=None,
                    sort_by="outlier",
                    channel_size=None,
                    outliers_only=outlier_gate,
                    recent_scan=True,
                    exclude_music=False,
                )
                n = len(res.videos) if res.videos else 0
                total_videos_seen += n
                logger.info("warm_discovery_cache_region: %s -> %d vídeos", iso, n)
            except Exception as exc:  # noqa: BLE001
                msg = f"{iso}: {exc}"
                logger.warning("warm_discovery_cache_region failed: %s", msg)
                errors.append(msg)
            if pause > 0:
                time.sleep(pause)

        return {
            "ok": len(errors) == 0 or total_videos_seen > 0,
            "regions_attempted": len(regs),
            "videos_returned_live": total_videos_seen,
            "errors": errors[:50],
            "outliers_only": outlier_gate,
        }
