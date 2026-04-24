from pydantic import BaseModel, Field


class ScrapeRequest(BaseModel):
    source: str = Field(..., description="Identificador da fonte, ex. mixkit")
    query: str = Field(..., min_length=1, description="Palavra-chave ou categoria a pesquisar")


class ScrapeResponse(BaseModel):
    source_id: str
    query_raw: str
    query_normalized: str
    cached: bool
    public_url: str
    source_page_url: str | None = None
    listing_url: str | None = None


class LookupResponse(BaseModel):
    found: bool
    source_id: str
    query_normalized: str
    public_url: str | None = None
    source_page_url: str | None = None
    created_at: str | None = None
