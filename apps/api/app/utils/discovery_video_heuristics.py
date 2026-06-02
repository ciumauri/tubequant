"""Heurísticas para filtros de discovery (faceless, monetização, receita/RPM estimados)."""

from __future__ import annotations

import re
from typing import Any

# RPM médio conservador quando não há categoria (USD por 1000 views).
_DEFAULT_RPM_USD = 3.5

_FACELESS_TITLE_PATTERNS = re.compile(
    r"(faceless|sem rosto|voice[\s-]?over|narrat|narração|narrador|stock footage|"
    r"text[\s-]?to[\s-]?speech|tts\b|ai voice|animação|animacao|animation channel|"
    r"storytime animation|facts channel|documentary style|documentário|documentario|"
    r"curiosidades|mistério|misterio|explicado|fatos\b|historia\b|história\b|"
    r"infográfico|infografico|compilação|compilacao|b-roll|b roll)",
    re.IGNORECASE,
)

_FACELESS_CHANNEL_PATTERNS = re.compile(
    r"(facts|stories|explained|mystery|history|finance|money|wealth|"
    r"productivity|motivation|stoic|philosophy|documentary|curiosidades|"
    r"histórias|historias|mistério|misterio|finanças|financas|educação|educacao|"
    r"narração|narracao|documentário|documentario|fatos|explicado|"
    r"bright side|kurzgesagt|infographics|the infographics)",
    re.IGNORECASE,
)

_NOT_FACELESS_PATTERNS = re.compile(
    r"\b(vlog|podcast|interview|react|reaction|live stream|grwm|makeup tutorial|"
    r"entrevista|daily vlog|rotina|makeup|unboxing pessoal|minha vida|meu dia)\b",
    re.IGNORECASE,
)


def title_channel_looks_faceless(title: str | None, channel_title: str | None) -> bool:
    """True se título/canal indicam formato faceless e não há sinais de vlog/podcast."""
    verdict = classify_faceless_heuristic(title, channel_title)
    return verdict is True


def classify_faceless_heuristic(title: str | None, channel_title: str | None) -> bool | None:
    """
    Classificação síncrona na ingestão.

    - True / False: sinais fortes no título ou canal.
    - None: ambíguo — deixar NULL no índice para o job PicoClaw.
    """
    t = (title or "").strip()
    c = (channel_title or "").strip()
    combined = f"{t} {c}".strip()
    if not combined:
        return None
    if _NOT_FACELESS_PATTERNS.search(combined):
        return False
    if _FACELESS_TITLE_PATTERNS.search(combined):
        return True
    if c and _FACELESS_CHANNEL_PATTERNS.search(c):
        return True
    return None


def has_monetization_traces(
    *,
    view_count: int | None,
    duration_seconds: int | None,
    category_id: str | None,
    video_format: str | None = None,
) -> bool:
    """Sinais públicos de monetização provável (não garante YPP)."""
    if view_count is None or view_count < 10_000:
        return False
    cat = (category_id or "").strip()
    if cat == "10":
        return False
    dur = int(duration_seconds) if duration_seconds is not None and duration_seconds > 0 else 0
    vf = (video_format or "").strip().lower()
    if dur >= 480:
        return True
    if vf == "long" and view_count >= 100_000:
        return True
    if view_count >= 500_000:
        return True
    return False


def passes_faceless_filter(title: str | None, channel_title: str | None) -> bool:
    return title_channel_looks_faceless(title, channel_title)


def passes_monetization_filter(
    *,
    view_count: int | None,
    duration_seconds: int | None,
    category_id: str | None,
    video_format: str | None = None,
) -> bool:
    return has_monetization_traces(
        view_count=view_count,
        duration_seconds=duration_seconds,
        category_id=category_id,
        video_format=video_format,
    )


def estimate_revenue_usd(view_count: int | None, *, rpm_usd: float = _DEFAULT_RPM_USD) -> float | None:
    if view_count is None or view_count <= 0:
        return None
    return float(view_count) / 1000.0 * float(rpm_usd)


def estimate_rpm_usd(
    view_count: int | None,
    duration_seconds: int | None,
    *,
    base_rpm: float = _DEFAULT_RPM_USD,
) -> float | None:
    if view_count is None or view_count <= 0:
        return None
    dur_min = (float(duration_seconds) / 60.0) if duration_seconds and duration_seconds > 0 else 8.0
    boost = min(2.0, 1.0 + dur_min / 60.0)
    return float(base_rpm) * boost


def passes_revenue_filter(
    view_count: int | None,
    revenue_from: float | None,
    revenue_to: float | None,
) -> bool:
    est = estimate_revenue_usd(view_count)
    if est is None:
        return revenue_from is None and revenue_to is None
    if revenue_from is not None and est < revenue_from:
        return False
    if revenue_to is not None and est > revenue_to:
        return False
    return True


def passes_rpm_filter(
    view_count: int | None,
    duration_seconds: int | None,
    rpm_from: float | None,
    rpm_to: float | None,
) -> bool:
    est = estimate_rpm_usd(view_count, duration_seconds)
    if est is None:
        return rpm_from is None and rpm_to is None
    if rpm_from is not None and est < rpm_from:
        return False
    if rpm_to is not None and est > rpm_to:
        return False
    return True


def sqlalchemy_monetization_traces(model: Any) -> Any:
    """Expressão SQLAlchemy alinhada a ``has_monetization_traces``."""
    from sqlalchemy import and_, or_

    return and_(
        model.view_count.isnot(None),
        model.view_count >= 10_000,
        or_(model.category_id.is_(None), model.category_id != "10"),
        or_(
            and_(model.duration_seconds.isnot(None), model.duration_seconds >= 480),
            and_(model.video_format == "long", model.view_count >= 100_000),
            model.view_count >= 500_000,
        ),
    )


def candidate_passes_post_filters(
    *,
    title: str | None,
    channel_title: str | None,
    view_count: int | None,
    duration_seconds: int | None,
    category_id: str | None,
    video_format: str | None,
    monetization: bool | None,
    revenue_from: float | None,
    revenue_to: float | None,
    rpm_from: float | None,
    rpm_to: float | None,
    classification_is_faceless: bool | None,
) -> bool:
    if monetization is True and not has_monetization_traces(
        view_count=view_count,
        duration_seconds=duration_seconds,
        category_id=category_id,
        video_format=video_format,
    ):
        return False
    if not passes_revenue_filter(view_count, revenue_from, revenue_to):
        return False
    if not passes_rpm_filter(view_count, duration_seconds, rpm_from, rpm_to):
        return False
    looks_faceless = title_channel_looks_faceless(title, channel_title)
    if classification_is_faceless is True and not looks_faceless:
        return False
    if classification_is_faceless is False and looks_faceless:
        return False
    return True
