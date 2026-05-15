"""Job: ingestão em massa do índice global (varredura recente por região ISO + pass «nicho» 15×10)."""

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

# 15 regiões × 10 queries = 150 buscas (alto volume) quando o pass está ligado.
_DEFAULT_NICHE_PASS_ISOS = (
    "US",
    "DE",
    "FR",
    "GB",
    "BR",
    "JP",
    "KR",
    "IN",
    "CA",
    "AU",
    "MX",
    "ES",
    "IT",
    "NL",
    "PT",
)

_DEFAULT_WARM_NICHE_QUERIES: tuple[str, ...] = (
    "gaming",
    "investing",
    "fitness workout",
    "tech review",
    "travel vlog",
    "cooking",
    "ai news",
    "comedy",
    "stock market",
    "motivation",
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


def _parse_niche_queries_csv(raw: str) -> list[str]:
    """Separador `;` no .env (vírgulas dentro do termo são permitidas)."""
    seen: set[str] = set()
    out: list[str] = []
    for part in (raw or "").split(";"):
        q = part.strip()
        if len(q) < 2:
            continue
        key = q.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(q[:200])
    return out


def _niche_queries_effective() -> list[str]:
    cfg = (settings.discovery_cache_warm_niche_queries or "").strip()
    parsed = _parse_niche_queries_csv(cfg) if cfg else list(_DEFAULT_WARM_NICHE_QUERIES)
    cap = max(1, min(int(settings.discovery_cache_warm_max_niches_per_job), 50))
    return parsed[:cap]


class RunWarmDiscoveryCacheRegionsUseCase:
    """
    Fase recente: todas as ISOs em ``DISCOVERY_CACHE_WARM_REGIONS`` ou fallback (~90 mercados).

    Fase opcional «nicho» (liga por defeito): **15 mercados prioritários × N queries**
    (~150 chamadas quando N=10) para encher índice além da varredura ``recent_scan``.

    Correr já: ``POST /api/channels/jobs/warm-discovery-cache`` (não espere só o cron semanal).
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
        warm_min = int(settings.discovery_cache_warm_min_views)
        min_views = warm_min if warm_min > 0 else None
        outlier_gate = (
            settings.discovery_cache_warm_outliers_only if outliers_only is None else outliers_only
        )

        if not regs:
            return {"ok": True, "regions": 0, "inserted_estimate": 0, "errors": [], "message": "lista de regiões vazia"}

        from app.services.discovery_job_log_service import append_discovery_job_log

        append_discovery_job_log(
            self._db,
            job_name="warm_discovery_cache_regions",
            level="INFO",
            message="Warm discovery: início fase recent_scan",
            payload={
                "regions": len(regs),
                "niche_pass_enabled": settings.discovery_cache_warm_enable_niche_pass,
                "min_views": warm_min if warm_min > 0 else None,
            },
        )

        uc = SearchVideosLiveUseCase(self._db)
        errors: list[str] = []
        total_videos_seen = 0
        recent_calls = 0
        niche_calls = 0

        for iso in regs:
            recent_calls += 1
            try:
                res = uc.execute(
                    query="",
                    country=iso,
                    limit=lim,
                    launch_id=None,
                    user_id=None,
                    continuation=None,
                    search_type=None,
                    min_views=min_views,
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
                logger.info("warm_discovery_cache_region recent: %s -> %d vídeos", iso, n)
                append_discovery_job_log(
                    self._db,
                    job_name="warm_discovery_cache_regions",
                    level="INFO",
                    message=f"recent_scan {iso} OK",
                    payload={"videos_returned_live": n, "phase": "recent_scan"},
                )
            except Exception as exc:  # noqa: BLE001
                msg = f"{iso} recent: {exc}"
                logger.warning("warm_discovery_cache_region failed: %s", msg)
                errors.append(msg)
                append_discovery_job_log(
                    self._db,
                    job_name="warm_discovery_cache_regions",
                    level="ERROR",
                    message=f"recent_scan {iso} falhou",
                    payload={"error": str(exc)[:500]},
                )
            if pause > 0:
                time.sleep(pause)

        niche_queries: list[str] = []
        niche_isos: list[str] = []
        if settings.discovery_cache_warm_enable_niche_pass:
            niche_cfg = (settings.discovery_cache_warm_niche_regions or "").strip()
            niche_isos = _parse_regions_csv(niche_cfg) if niche_cfg else list(_DEFAULT_NICHE_PASS_ISOS)
            niche_queries = _niche_queries_effective()
            append_discovery_job_log(
                self._db,
                job_name="warm_discovery_cache_regions",
                level="INFO",
                message="Warm discovery: início niche_pass",
                payload={
                    "regions": len(niche_isos),
                    "queries_per_region": len(niche_queries),
                },
            )
            for iso in niche_isos:
                iso_videos = 0
                for nq in niche_queries:
                    niche_calls += 1
                    try:
                        res = uc.execute(
                            query=nq,
                            country=iso,
                            limit=lim,
                            launch_id=None,
                            user_id=None,
                            continuation=None,
                            search_type=None,
                            min_views=min_views,
                            max_views=None,
                            date_range=None,
                            sort_by="outlier",
                            channel_size=None,
                            outliers_only=outlier_gate,
                            recent_scan=False,
                            exclude_music=False,
                        )
                        n = len(res.videos) if res.videos else 0
                        iso_videos += n
                        total_videos_seen += n
                        logger.info("warm_discovery_cache niche: %s q=%r -> %d", iso, nq[:40], n)
                    except Exception as exc:  # noqa: BLE001
                        msg = f"{iso} niche {nq[:24]}: {exc}"
                        logger.warning("warm_discovery_cache_region niche failed: %s", msg)
                        errors.append(msg)
                    if pause > 0:
                        time.sleep(pause)
                append_discovery_job_log(
                    self._db,
                    job_name="warm_discovery_cache_regions",
                    level="INFO",
                    message=f"niche_pass {iso} OK",
                    payload={
                        "videos_returned_live": iso_videos,
                        "queries": len(niche_queries),
                        "phase": "niche_pass",
                    },
                )

        out = {
            "ok": len(errors) == 0 or total_videos_seen > 0,
            "regions_attempted": len(regs),
            "recent_scan_calls": recent_calls,
            "niche_pass_calls": niche_calls,
            "niche_pass_regions": len(niche_isos),
            "niche_pass_queries": len(niche_queries),
            "videos_returned_live": total_videos_seen,
            "errors": errors[:50],
            "outliers_only": outlier_gate,
            "min_views_applied": warm_min if warm_min > 0 else None,
        }
        append_discovery_job_log(
            self._db,
            job_name="warm_discovery_cache_regions",
            level="INFO",
            message="Warm discovery: concluído",
            payload={
                "ok": out["ok"],
                "videos_returned_live": total_videos_seen,
                "recent_scan_calls": recent_calls,
                "niche_pass_calls": niche_calls,
                "errors_sample": errors[:5],
            },
        )
        return out
