"""Escreve e lista logs dos jobs discovery (Celery → Admin monitor)."""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


def append_discovery_job_log(
    db: Session,
    *,
    job_name: str,
    level: str,
    message: str,
    payload: dict[str, Any] | list[Any] | None = None,
) -> None:
    try:
        from app.models.discovery_job_log import DiscoveryJobLog

        row = DiscoveryJobLog(
            job_name=(job_name or "")[:64],
            level=(level or "INFO")[:16],
            message=message or "",
            payload=payload,
        )
        db.add(row)
        db.commit()
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        logger.warning("discovery_job_log append falhou (ignorado): %s", exc)


def list_discovery_job_logs(db: Session, *, limit: int = 50, job_name: str | None = None):
    from app.models.discovery_job_log import DiscoveryJobLog

    cap = max(1, min(int(limit), 200))
    q = db.query(DiscoveryJobLog).order_by(DiscoveryJobLog.created_at.desc())
    jn = (job_name or "").strip()
    if jn:
        q = q.filter(DiscoveryJobLog.job_name == jn[:64])
    return q.limit(cap).all()
