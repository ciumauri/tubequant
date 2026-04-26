"""
Configuração global de stock de vídeo (Pexels / Pixabay / Vecteezy) em platform_settings.

Valores no banco sobrescrevem o .env quando preenchidos. Toggles `*_enabled` desligam a fonte
mesmo que a chave exista no .env.
"""

from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass
from typing import Any, Dict, Literal, Optional

from sqlalchemy.orm import Session

from app.core.config import settings
from app.services.stock_clip_aspect import (
    StockClipAspectMode,
    parse_stock_clip_aspect_mode,
    stock_clip_aspect_mode_from_env,
)
from app.models.platform_setting import PlatformSetting
from app.services.scraper_broll_registry import (
    KNOWN_SCRAPER_SOURCE_IDS,
    STOCK_BROLL_ID_MIXKIT,
    ordered_valid_scraper_ids_from_list,
    scraper_source_catalog_for_admin,
)

logger = logging.getLogger(__name__)

BrollMode = Literal["api", "scraper", "both"]

# Re-export para testes e código que importava estes nomes deste módulo.
# Fonte de verdade: ``scraper_broll_registry``.
SCRAPER_SOURCE_CATALOG: list[dict[str, str]] = scraper_source_catalog_for_admin()

STOCK_VIDEO_PROVIDERS_KEY = "stock_video_providers"


def _s(v: Any) -> str:
    if v is None:
        return ""
    return str(v).strip()


def _load_stored_dict(db: Session) -> Dict[str, Any]:
    row = (
        db.query(PlatformSetting)
        .filter(PlatformSetting.key == STOCK_VIDEO_PROVIDERS_KEY)
        .first()
    )
    if not row or not (row.value or "").strip():
        return {}
    try:
        data = json.loads(row.value)
        return data if isinstance(data, dict) else {}
    except json.JSONDecodeError:
        logger.warning("stock_video_providers JSON inválido no banco; ignorando.")
        return {}


def _env_stock_broll_ai_only() -> bool:
    v = (os.getenv("STOCK_BROLL_AI_ONLY") or "1").strip().lower()
    return v not in ("0", "false", "no", "off")


def _env_ai_only_stock_sources() -> tuple[bool, bool]:
    """Quais fontes entram na rotação em modo só-vídeo-IA (sem entrada na BD). Default: ambas."""
    raw = (os.getenv("STOCK_BROLL_AI_ONLY_SOURCES") or "pixabay,vecteezy").strip().lower()
    parts = {p.strip() for p in raw.split(",") if p.strip()}
    if not parts:
        return True, True
    use_px = "pixabay" in parts
    use_vz = "vecteezy" in parts
    if not use_px and not use_vz:
        return True, True
    return use_px, use_vz


def _resolve_ai_only_stock_sources(stored: Dict[str, Any]) -> tuple[bool, bool]:
    """(usar_pixabay_para_ia, usar_vecteezy_para_ia) quando stock_broll_ai_only está ativo."""
    raw = stored.get("ai_only_stock_sources")
    if isinstance(raw, list):
        allow = {str(x).strip().lower() for x in raw if str(x).strip()}
        allow &= {"pixabay", "vecteezy"}
        if not allow:
            return True, True
        return "pixabay" in allow, "vecteezy" in allow
    return _env_ai_only_stock_sources()


def _bool_from_stored(stored: Dict[str, Any], key: str, *, default: bool) -> bool:
    if key not in stored:
        return default
    return bool(stored[key])


def _parse_vecteezy_account_id(raw: str) -> Optional[int]:
    if not raw:
        return None
    try:
        return int(raw)
    except ValueError:
        return None


@dataclass(frozen=True)
class ResolvedStockVideoConfig:
    pexels_key: str
    pexels_enabled: bool
    pixabay_key: str
    pixabay_enabled: bool
    vecteezy_account_id: Optional[int]
    vecteezy_api_key: str
    vecteezy_enabled: bool
    stock_broll_ai_only: bool
    """Com só-vídeo-IA, se cada fonte entra na pesquisa (Pixabay content_type=ai, Vecteezy ai_generated)."""
    ai_only_use_pixabay: bool
    ai_only_use_vecteezy: bool
    broll_mode: BrollMode
    """Onde procurar clipes: só APIs, só scraper, ou ambos (APIs primeiro, depois Scraper)."""
    scraper_enabled_source_ids: tuple[str, ...]
    """IDs de sítio scraper activos, pela ordem guardada (prioridade de fallback após a API)."""
    mixkit_enabled: bool
    """Redundante com `mixkit` em scraper_enabled_source_ids; mantido p/ legado/JSON."""
    scraper_broll_enabled: bool
    """Efectivo: override em `stock_video_providers.scraper_broll_enabled` ou env FEATURE_SCRAPER_BROLL."""
    stock_clip_aspect: StockClipAspectMode
    """match_output: orientação e mínimos seguem o canvas do render; landscape/portrait forçam 16:9 / 9:16 nas APIs e nos scrapers."""


def _stock_clip_aspect_resolved(s: Dict[str, Any]) -> StockClipAspectMode:
    if "stock_clip_aspect" in s:
        return parse_stock_clip_aspect_mode(s.get("stock_clip_aspect"))
    env_m = stock_clip_aspect_mode_from_env()
    if env_m is not None:
        return env_m
    return "match_output"


def _broll_mode_from_stored(s: Dict[str, Any]) -> BrollMode:
    raw = (s.get("broll_mode") or "api")
    m = str(raw).strip().lower()
    if m in ("api", "scraper", "both"):
        return m  # type: ignore[return-value]
    return "api"


def _scraper_source_ids_resolved(s: Dict[str, Any]) -> tuple[str, ...]:
    """Lista ordenada de scrapers a usar no worker."""
    raw = s.get("scraper_enabled_sources")
    if isinstance(raw, list):
        return tuple(ordered_valid_scraper_ids_from_list(raw))
    if _bool_from_stored(s, "mixkit_enabled", default=False):
        return (STOCK_BROLL_ID_MIXKIT,)
    return tuple()


def _effective_scraper_broll(s: Dict[str, Any]) -> bool:
    if "scraper_broll_enabled" in s:
        return bool(s["scraper_broll_enabled"])
    return bool(getattr(settings, "feature_scraper_broll", False))


def resolve_stock_video_config(db: Session) -> ResolvedStockVideoConfig:
    """Merge DB + .env para o worker e StockBrollProvider."""
    s = _load_stored_dict(db)
    pe_en = _bool_from_stored(s, "pexels_enabled", default=True)
    pi_en = _bool_from_stored(s, "pixabay_enabled", default=True)
    vz_en = _bool_from_stored(s, "vecteezy_enabled", default=True)
    if "stock_broll_ai_only" in s:
        ai_only = bool(s["stock_broll_ai_only"])
    else:
        ai_only = _env_stock_broll_ai_only()

    pk = _s(s.get("pexels_api_key")) or _s(os.getenv("PEXELS_API_KEY"))
    xk = _s(s.get("pixabay_api_key")) or _s(os.getenv("PIXABAY_API_KEY"))
    vk = _s(s.get("vecteezy_api_key")) or _s(os.getenv("VECTEEZY_API_KEY"))
    acc_stored = _s(s.get("vecteezy_account_id"))
    acc = _parse_vecteezy_account_id(acc_stored) if acc_stored else None
    if acc is None:
        acc = _parse_vecteezy_account_id(_s(os.getenv("VECTEEZY_ACCOUNT_ID")))

    apx, avz = _resolve_ai_only_stock_sources(s)
    b_mode = _broll_mode_from_stored(s)
    s_ids = _scraper_source_ids_resolved(s)
    m_en = STOCK_BROLL_ID_MIXKIT in s_ids
    s_en = _effective_scraper_broll(s)
    aspect = _stock_clip_aspect_resolved(s)

    return ResolvedStockVideoConfig(
        pexels_key=pk,
        pexels_enabled=pe_en,
        pixabay_key=xk,
        pixabay_enabled=pi_en,
        vecteezy_account_id=acc,
        vecteezy_api_key=vk,
        vecteezy_enabled=vz_en,
        stock_broll_ai_only=ai_only,
        ai_only_use_pixabay=apx,
        ai_only_use_vecteezy=avz,
        broll_mode=b_mode,
        scraper_enabled_source_ids=s_ids,
        mixkit_enabled=m_en,
        scraper_broll_enabled=s_en,
        stock_clip_aspect=aspect,
    )


def apply_ai_only_implicit_enables(r: ResolvedStockVideoConfig) -> ResolvedStockVideoConfig:
    """
    Com «só vídeo IA», o Pexels não aplica o filtro de IA; muitos utilizadores desligam os três toggles
    mas mantêm chaves Pixabay/Vecteezy. Se nenhuma fonte estiver explicitamente ativa com credenciais,
    activamos Pixabay e/ou Vecteezy quando existirem credenciais (comportamento de runtime alinhado ao admin).
    """
    if not r.stock_broll_ai_only:
        return r
    has_explicit = (
        (r.pexels_enabled and bool(r.pexels_key))
        or (r.pixabay_enabled and bool(r.pixabay_key))
        or (
            r.vecteezy_enabled
            and r.vecteezy_account_id is not None
            and bool(r.vecteezy_api_key)
        )
    )
    if has_explicit:
        return r
    new_pi = r.pixabay_enabled
    new_vz = r.vecteezy_enabled
    if r.ai_only_use_pixabay and bool(r.pixabay_key):
        new_pi = True
    if r.ai_only_use_vecteezy and r.vecteezy_account_id is not None and bool(r.vecteezy_api_key):
        new_vz = True
    if new_pi == r.pixabay_enabled and new_vz == r.vecteezy_enabled:
        return r
    return ResolvedStockVideoConfig(
        pexels_key=r.pexels_key,
        pexels_enabled=r.pexels_enabled,
        pixabay_key=r.pixabay_key,
        pixabay_enabled=new_pi,
        vecteezy_account_id=r.vecteezy_account_id,
        vecteezy_api_key=r.vecteezy_api_key,
        vecteezy_enabled=new_vz,
        stock_broll_ai_only=r.stock_broll_ai_only,
        ai_only_use_pixabay=r.ai_only_use_pixabay,
        ai_only_use_vecteezy=r.ai_only_use_vecteezy,
        broll_mode=r.broll_mode,
        scraper_enabled_source_ids=r.scraper_enabled_source_ids,
        mixkit_enabled=r.mixkit_enabled,
        scraper_broll_enabled=r.scraper_broll_enabled,
        stock_clip_aspect=r.stock_clip_aspect,
    )


def resolve_stock_video_runtime_config(db: Session) -> ResolvedStockVideoConfig:
    """Config usada pelo Celery e validações de enqueue (inclui regras só-IA)."""
    return apply_ai_only_implicit_enables(resolve_stock_video_config(db))


def stock_broll_any_configured(db: Session) -> bool:
    r = resolve_stock_video_runtime_config(db)
    api_ok = (
        (r.pexels_enabled and bool(r.pexels_key))
        or (r.pixabay_enabled and bool(r.pixabay_key))
        or (
            r.vecteezy_enabled
            and r.vecteezy_account_id is not None
            and bool(r.vecteezy_api_key)
        )
    )
    scraper_ok = bool(r.scraper_broll_enabled and len(r.scraper_enabled_source_ids) > 0)
    if r.broll_mode == "api":
        return api_ok
    if r.broll_mode == "scraper":
        return scraper_ok
    if r.broll_mode == "both":
        return api_ok or scraper_ok
    return api_ok


def get_stock_video_providers_admin_view(db: Session) -> Dict[str, Any]:
    """Painel admin: toggles, chaves efetivas (BD + .env), flags de origem no BD.

    As chaves são devolvidas em texto claro só neste endpoint (protegido por admin).
    """
    s = _load_stored_dict(db)
    r = resolve_stock_video_config(db)
    s_scraper_src = "database" if "scraper_broll_enabled" in s else "environment"
    s_switch = (
        bool(s["scraper_broll_enabled"])
        if "scraper_broll_enabled" in s
        else bool(getattr(settings, "feature_scraper_broll", False))
    )

    # Badges no admin: credenciais presentes (chave / ID+chave), independentemente do toggle de cada fonte.
    # O runtime continua a usar stock_broll_any_configured (fonte ativa + credenciais).
    def _eff_pexels() -> bool:
        return bool(r.pexels_key)

    def _eff_pix() -> bool:
        return bool(r.pixabay_key)

    def _eff_vz() -> bool:
        return r.vecteezy_account_id is not None and bool(r.vecteezy_api_key)

    vz_id_display = _s(s.get("vecteezy_account_id")) or _s(os.getenv("VECTEEZY_ACCOUNT_ID"))
    ai_src = sorted(
        x
        for x, on in (
            ("pixabay", r.ai_only_use_pixabay),
            ("vecteezy", r.ai_only_use_vecteezy),
        )
        if on
    )
    if not ai_src:
        ai_src = ["pixabay", "vecteezy"]

    return {
        "pexels_enabled": _bool_from_stored(s, "pexels_enabled", default=True),
        "pixabay_enabled": _bool_from_stored(s, "pixabay_enabled", default=True),
        "vecteezy_enabled": _bool_from_stored(s, "vecteezy_enabled", default=True),
        "stock_broll_ai_only": r.stock_broll_ai_only,
        "ai_only_stock_sources": ai_src,
        "vecteezy_account_id": vz_id_display,
        "pexels_api_key": r.pexels_key,
        "pixabay_api_key": r.pixabay_key,
        "vecteezy_api_key": r.vecteezy_api_key,
        "pexels_configured": _eff_pexels(),
        "pixabay_configured": _eff_pix(),
        "vecteezy_configured": _eff_vz(),
        "any_source_configured": stock_broll_any_configured(db),
        "pexels_api_key_set_in_db": bool(_s(s.get("pexels_api_key"))),
        "pixabay_api_key_set_in_db": bool(_s(s.get("pixabay_api_key"))),
        "vecteezy_api_key_set_in_db": bool(_s(s.get("vecteezy_api_key"))),
        "vecteezy_account_id_set_in_db": bool(_s(s.get("vecteezy_account_id"))),
        "broll_mode": r.broll_mode,
        "mixkit_enabled": r.mixkit_enabled,
        "scraper_enabled_sources": list(r.scraper_enabled_source_ids),
        "scraper_source_catalog": list(SCRAPER_SOURCE_CATALOG),
        "scraper_broll_enabled": s_switch,
        "scraper_broll_enabled_effective": r.scraper_broll_enabled,
        "scraper_broll_source": s_scraper_src,
        "broll_priority_note": (
            "Com API e Scraper activos: primeiro Pexels/Pixabay/Vecteezy (ordem aleatória entre as que tiverem chave e estiverem ligadas); "
            "só se nenhuma devolver clipe, tentam-se as fontes de Scraper na ordem configurada (hoje: Mixkit se estiver no painel)."
        ),
        "stock_clip_aspect": r.stock_clip_aspect,
        "stock_clip_aspect_note": (
            "match_output: clipes alinhados à resolução do vídeo (ex. 1920×1080 → landscape; futuro 1080×1920 → portrait). "
            "landscape / portrait forçam pesquisa e filtro em todo o pipeline (APIs + scrapers)."
        ),
    }


def merge_stock_video_providers_patch(db: Session, patch: Dict[str, Any]) -> None:
    current = _load_stored_dict(db)
    bool_keys = (
        "pexels_enabled",
        "pixabay_enabled",
        "vecteezy_enabled",
        "stock_broll_ai_only",
    )
    secret_keys = ("pexels_api_key", "pixabay_api_key", "vecteezy_api_key")

    for k in bool_keys:
        if k not in patch:
            continue
        v = patch[k]
        if v is None:
            current.pop(k, None)
            continue
        current[k] = bool(v)

    for k in secret_keys:
        if k not in patch:
            continue
        v = patch[k]
        if v is None:
            current.pop(k, None)
            continue
        if isinstance(v, str) and v.strip() == "":
            current.pop(k, None)
        else:
            current[k] = str(v).strip()

    if "vecteezy_account_id" in patch:
        v = patch["vecteezy_account_id"]
        if v is None or (isinstance(v, str) and str(v).strip() == ""):
            current.pop("vecteezy_account_id", None)
        else:
            current["vecteezy_account_id"] = str(v).strip()

    if "ai_only_stock_sources" in patch:
        v = patch["ai_only_stock_sources"]
        if v is None:
            current.pop("ai_only_stock_sources", None)
        elif isinstance(v, list):
            allow = sorted(
                {str(x).strip().lower() for x in v if str(x).strip()} & {"pixabay", "vecteezy"}
            )
            if not allow:
                current.pop("ai_only_stock_sources", None)
            else:
                current["ai_only_stock_sources"] = allow

    if "scraper_enabled_sources" in patch:
        v = patch["scraper_enabled_sources"]
        if v is None:
            current.pop("scraper_enabled_sources", None)
            current["mixkit_enabled"] = False
        elif isinstance(v, list):
            allow = ordered_valid_scraper_ids_from_list(v)
            if not allow:
                current.pop("scraper_enabled_sources", None)
                current["mixkit_enabled"] = False
            else:
                current["scraper_enabled_sources"] = allow
                current["mixkit_enabled"] = STOCK_BROLL_ID_MIXKIT in allow

    if "mixkit_enabled" in patch and "scraper_enabled_sources" not in patch:
        v = bool(patch["mixkit_enabled"])
        current["mixkit_enabled"] = v
        existing: list[str] = ordered_valid_scraper_ids_from_list(
            [x for x in (current.get("scraper_enabled_sources") or []) if x in KNOWN_SCRAPER_SOURCE_IDS]
        )
        if v and STOCK_BROLL_ID_MIXKIT not in existing:
            existing = existing + (
                [STOCK_BROLL_ID_MIXKIT] if STOCK_BROLL_ID_MIXKIT in KNOWN_SCRAPER_SOURCE_IDS else []
            )
        if not v:
            existing = [x for x in existing if x != STOCK_BROLL_ID_MIXKIT]
        if existing:
            current["scraper_enabled_sources"] = ordered_valid_scraper_ids_from_list(existing)
        else:
            current.pop("scraper_enabled_sources", None)

    for k in ("scraper_broll_enabled",):
        if k not in patch:
            continue
        v = patch[k]
        if v is None:
            current.pop(k, None)
        else:
            current[k] = bool(v)

    if "broll_mode" in patch:
        v = patch["broll_mode"]
        if v is None or (isinstance(v, str) and not str(v).strip()):
            current.pop("broll_mode", None)
        else:
            m = str(v).strip().lower()
            if m in ("api", "scraper", "both"):
                current["broll_mode"] = m

    if "stock_clip_aspect" in patch:
        v = patch["stock_clip_aspect"]
        if v is None or (isinstance(v, str) and not str(v).strip()):
            current.pop("stock_clip_aspect", None)
        else:
            current["stock_clip_aspect"] = parse_stock_clip_aspect_mode(v)

    row = (
        db.query(PlatformSetting)
        .filter(PlatformSetting.key == STOCK_VIDEO_PROVIDERS_KEY)
        .first()
    )
    payload = json.dumps(current, ensure_ascii=False)
    if row:
        row.value = payload
    else:
        db.add(PlatformSetting(key=STOCK_VIDEO_PROVIDERS_KEY, value=payload))
    db.commit()
