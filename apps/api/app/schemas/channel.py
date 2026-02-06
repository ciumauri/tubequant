from datetime import datetime
from pydantic import BaseModel, Field


class ChannelCreate(BaseModel):
    """Payload para adicionar um canal (ID do YouTube ou handle @nome)."""
    channel_id: str = Field(
        ...,
        min_length=1,
        max_length=100,
        description="YouTube Channel ID (UC...) ou handle (ex: @codigofontetv ou codigofontetv)",
    )

    class Config:
        json_schema_extra = {"example": {"channel_id": "UC_x5XG1OV2P6uZZ5FSM9Ttw"}}


class ChannelResponse(BaseModel):
    id: str
    user_id: str
    title: str | None
    thumbnail_url: str | None
    custom_url: str | None
    sub_count: int | None
    avg_views_baseline: float | None
    last_updated: datetime | None

    class Config:
        from_attributes = True
