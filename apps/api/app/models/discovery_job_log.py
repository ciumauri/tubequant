"""Linhas de auditoria dos jobs Celery discovery (monitor admin)."""

from sqlalchemy import BigInteger, Column, DateTime, JSON, String, Text
from sqlalchemy.sql import func

from app.core.database import Base


class DiscoveryJobLog(Base):
    __tablename__ = "discovery_job_logs"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    job_name = Column(String(64), nullable=False)
    level = Column(String(16), nullable=False)
    message = Column(Text(), nullable=False)
    payload = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
