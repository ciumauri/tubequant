"""Respostas do monitor discovery no admin."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class AdminDiscoveryJobLogItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    job_name: str
    level: str
    message: str
    payload: dict | list | None = None
    created_at: datetime


class AdminDiscoveryJobLogsResponse(BaseModel):
    items: list[AdminDiscoveryJobLogItem]


class AdminDiscoveryStatsByCountryResponse(BaseModel):
    total_indexed: int = Field(..., ge=0)
    by_country: dict[str, int] = Field(default_factory=dict)


class AdminDiscoveryQueueJobResponse(BaseModel):
    ok: bool = True
    queued: bool = True
    task_id: str | None = None
    detail: str | None = None


class AdminDiscoveryExcludeVideoResponse(BaseModel):
    ok: bool = True
    video_id: str
    excluded_total: int = Field(..., ge=0, description="Total na blocklist após esta exclusão")


class AdminDiscoveryTaskStatusResponse(BaseModel):
    """Estado da tarefa no broker (útil quando job-logs está vazio = worker não correu)."""

    task_id: str
    state: str
    ready: bool
    error_message: str | None = None
