"""Parse de data de publicação para o índice discovery."""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone


def parse_video_published_at(
    *,
    published_at: datetime | None = None,
    published_time_text: str | None = None,
) -> datetime | None:
    """ISO/Data API, texto relativo do scrape ('há 1 ano') ou datetime já resolvido."""
    if published_at is not None:
        dt = published_at
        if dt.tzinfo is None:
            return dt.replace(tzinfo=timezone.utc)
        return dt
    text = (published_time_text or "").strip()
    if not text:
        return None
    if "T" in text or (len(text) >= 10 and text[:4].isdigit()):
        try:
            return datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            pass
    return parse_relative_published_text(text)


def parse_relative_published_text(text: str) -> datetime | None:
    """Converte 'há 9 dias', '1 year ago', etc. em datetime UTC aproximado."""
    raw = (text or "").strip().lower()
    if not raw:
        return None

    now = datetime.now(timezone.utc)
    if raw in ("ontem", "yesterday"):
        return now - timedelta(days=1)
    if raw in ("hoje", "today"):
        return now

    unit_days = {
        "hora": 1 / 24,
        "horas": 1 / 24,
        "hour": 1 / 24,
        "hours": 1 / 24,
        "dia": 1,
        "dias": 1,
        "day": 1,
        "days": 1,
        "semana": 7,
        "semanas": 7,
        "week": 7,
        "weeks": 7,
        "mês": 30,
        "mes": 30,
        "meses": 30,
        "month": 30,
        "months": 30,
        "ano": 365,
        "anos": 365,
        "year": 365,
        "years": 365,
    }

    patterns = [
        r"(?:há|)(?:\s*(\d+))\s*(" + "|".join(unit_days.keys()) + r")\b",
        r"(\d+)\s*(" + "|".join(unit_days.keys()) + r")\s+ago\b",
    ]
    for pat in patterns:
        m = re.search(pat, raw)
        if not m:
            continue
        try:
            n = int(m.group(1))
        except (TypeError, ValueError):
            continue
        unit = m.group(2)
        days = unit_days.get(unit)
        if days is None:
            continue
        return now - timedelta(days=float(n) * days)
    return None


def parse_publish_date_from_watch_html(html: str) -> datetime | None:
    """Extrai data de publicação do HTML da watch page (sem Data API)."""
    if not html:
        return None

    m = re.search(r'"publishDate"\s*:\s*"(\d{4}-\d{2}-\d{2})"', html)
    if m:
        try:
            return datetime.fromisoformat(m.group(1)).replace(tzinfo=timezone.utc)
        except ValueError:
            pass

    m = re.search(r'"uploadDate"\s*:\s*"(\d{8})"', html)
    if m:
        try:
            return datetime.strptime(m.group(1), "%Y%m%d").replace(tzinfo=timezone.utc)
        except ValueError:
            pass

    m = re.search(r'"datePublished"\s*:\s*"([^"]+)"', html)
    if m:
        iso = parse_video_published_at(published_time_text=m.group(1))
        if iso:
            return iso

    m = re.search(
        r'"publishedTimeText".{0,500}?"simpleText"\s*:\s*"([^"]+)"',
        html,
        re.DOTALL,
    )
    if m:
        rel = parse_relative_published_text(m.group(1))
        if rel:
            return rel

    m = re.search(
        r'"publishedTimeText".{0,500}?"runs"\s*:\s*\[.{0,200}?"text"\s*:\s*"([^"]+)"',
        html,
        re.DOTALL,
    )
    if m:
        rel = parse_relative_published_text(m.group(1))
        if rel:
            return rel
    return None
