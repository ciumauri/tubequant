from pydantic import BaseModel
from typing import Optional, List
from enum import Enum


class GradeEnum(str, Enum):
    A_PLUS = "A+"
    A = "A"
    A_MINUS = "A-"
    B_PLUS = "B+"
    B = "B"
    B_MINUS = "B-"
    C_PLUS = "C+"
    C = "C"
    C_MINUS = "C-"
    D_PLUS = "D+"
    D = "D"
    D_MINUS = "D-"
    F = "F"


class GradeFactors(BaseModel):
    growth_rate: float
    engagement_rate: float
    consistency: float
    quality_score: float


class ChannelGradeResponse(BaseModel):
    grade: str
    score: float
    factors: GradeFactors
    explanation: str


class ChannelRankingResponse(BaseModel):
    channel_id: str
    title: str
    thumbnail_url: str
    sub_count: int
    view_count: int
    video_count: int
    category: Optional[str]
    grade: str
    global_rank: int
    category_rank: Optional[int]
    country_rank: Optional[int]
    growth_7d: float
    growth_30d: float
    estimated_monthly_earnings: Optional[float]
    created_at: str


class RankingListResponse(BaseModel):
    channels: List[ChannelRankingResponse]
    total: int
    has_more: bool
    filters_applied: dict


class ChannelComparisonResponse(BaseModel):
    channel1: ChannelRankingResponse
    channel2: ChannelRankingResponse
    comparison: dict


class RankingFilters(BaseModel):
    category: Optional[str] = None
    country: Optional[str] = None
    min_subscribers: Optional[int] = None
    max_subscribers: Optional[int] = None
    sort_by: Optional[str] = "subscribers"
    order: Optional[str] = "desc"
    limit: Optional[int] = 50
    offset: Optional[int] = 0
