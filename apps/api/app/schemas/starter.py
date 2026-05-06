"""Schemas para Starter AI endpoints."""

from datetime import datetime
from decimal import Decimal
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field, field_validator


# Niche and Subniche schemas
# Nota: NicheBase.category = agrupamento/alias do nicho (sistema), não categoria YouTube (ver docs/CATEGORIA_VS_NICHO.md)
class NicheBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    category: Optional[str] = Field(
        None, max_length=100
    )  # nicho/segmento (ex.: "Technology"), não categoria YouTube
    description: Optional[str] = None


class NicheCreate(NicheBase):
    pass


class Niche(NicheBase):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True


class SubnicheBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None


class SubnicheCreate(SubnicheBase):
    niche_id: int


class Subniche(SubnicheBase):
    id: int
    niche_id: int
    created_at: datetime

    class Config:
        from_attributes = True


# Score schemas
class NicheScoreBase(BaseModel):
    score: float = Field(..., ge=0, le=100)
    competition_score: float = Field(..., ge=0, le=100)
    growth_score: float = Field(..., ge=0, le=100)
    monetization_score: float = Field(..., ge=0, le=100)
    outlier_rate: float = Field(..., ge=0)
    avg_vph: float = Field(..., ge=0)


class NicheScore(NicheScoreBase):
    id: int
    niche_id: int
    calculated_at: datetime

    class Config:
        from_attributes = True


class SubnicheScore(NicheScoreBase):
    id: int
    subniche_id: int
    calculated_at: datetime

    class Config:
        from_attributes = True


# Niche with score for API responses
class NicheWithScore(Niche):
    score: Optional[float] = None
    competition_score: Optional[float] = None
    growth_score: Optional[float] = None
    monetization_score: Optional[float] = None
    outlier_rate: Optional[float] = None
    avg_vph: Optional[float] = None
    score_calculated_at: Optional[datetime] = None


class SubnicheWithScore(Subniche):
    score: Optional[float] = None
    competition_score: Optional[float] = None
    growth_score: Optional[float] = None
    monetization_score: Optional[float] = None
    outlier_rate: Optional[float] = None
    avg_vph: Optional[float] = None
    score_calculated_at: Optional[datetime] = None


# Video Format schemas
class VideoFormatBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    hook_template: Optional[str] = None
    structure_json: Optional[Dict[str, Any]] = None
    recommended_duration_seconds: Optional[int] = Field(None, gt=0)
    thumbnail_rules: Optional[Dict[str, Any]] = None
    cta_template: Optional[str] = None


class VideoFormatCreate(VideoFormatBase):
    subniche_id: Optional[int] = None
    niche_id: Optional[int] = None


class VideoFormat(VideoFormatBase):
    id: int
    subniche_id: Optional[int]
    niche_id: Optional[int]
    created_at: datetime

    class Config:
        from_attributes = True


# Content Plan schemas
class ContentPlanBase(BaseModel):
    period_days: int = Field(..., gt=0, le=365)
    plan_json: Optional[str] = None  # JSON string, not dict


class ContentPlanCreate(ContentPlanBase):
    niche_id: int
    subniche_id: Optional[int] = None


class ContentPlan(ContentPlanBase):
    id: str
    user_id: str
    niche_id: int
    subniche_id: Optional[int]
    created_at: datetime

    class Config:
        from_attributes = True


# User Progress schemas
class UserProgressBase(BaseModel):
    step: str = Field(..., min_length=1, max_length=255)
    status: str = Field(..., pattern="^(pending|completed|skipped)$")


class UserProgressCreate(UserProgressBase):
    plan_id: str


class UserProgress(UserProgressBase):
    id: int
    user_id: str
    plan_id: str
    updated_at: datetime

    class Config:
        from_attributes = True


# Recommendation schemas
class RecommendationRequest(BaseModel):
    goal: str = Field(..., pattern="^(income|personal|business)$")
    country: Optional[str] = Field(None, min_length=2, max_length=2)
    time_available_hours: Optional[int] = Field(None, ge=1, le=168)


class RecommendationResponse(BaseModel):
    niches: List[NicheWithScore]
    subniches: List[SubnicheWithScore]
    total_results: int
    filters_applied: Dict[str, Any]


# Content Plan status (para fluxo Caso A/B/C)
class ContentPlanStatusResponse(BaseModel):
    has_session: bool = False  # true se usuário já tem nicho (ex.: último plano)
    has_plan: bool = False
    session_id: Optional[str] = None
    selected_niche: Optional[str] = None
    selected_subniche: Optional[str] = None
    last_plan_id: Optional[str] = None  # para redirect ou quick create
    niche_id: Optional[int] = None  # ID do nicho (para Day 1 do Roadmap / intelligence)
    subniche_id: Optional[int] = None  # ID do subnicho quando escolhido (RPM/canais vêm daqui)
    can_generate_content_plan: bool = False  # true quando Fase 2 do Roadmap está completa


# Plano de conteúdo é sempre 21 dias (roadmap Meu Lançamento)
CONTENT_PLAN_PERIOD_DAYS = 21


class ContentPlanGenerationRequest(BaseModel):
    niche_id: str  # Mudar para string para aceitar source
    subniche_id: Optional[int] = None
    period_days: int = Field(21, description="Duração do plano: sempre 21 dias")
    goal: Optional[str] = None
    time_available_hours: Optional[int] = None
    format: Optional[str] = Field(
        "mixed", pattern="^(shorts|long|mixed)$"
    )  # shorts | long | mixed
    effort: Optional[str] = Field("30min", pattern="^(15min|30min|1h)$")  # 15min | 30min | 1h
    mode: Optional[str] = Field(
        "viral", pattern="^(safe|viral|authority)$"
    )  # Seguro | Viral | Autoridade

    @field_validator("period_days")
    @classmethod
    def period_days_fixed(cls, v: int) -> int:
        if v != CONTENT_PLAN_PERIOD_DAYS:
            return CONTENT_PLAN_PERIOD_DAYS
        return v


class ContentPlanGenerationResponse(BaseModel):
    plan: ContentPlan
    estimated_videos: int
    difficulty_level: str
    success_probability: float


# Progress tracking
class ProgressUpdateRequest(BaseModel):
    step: str
    status: str = Field(..., pattern="^(pending|completed|skipped)$")


class ProgressUpdateResponse(BaseModel):
    progress: UserProgress
    completion_rate: float
    next_step: Optional[str] = None


class NicheMatchFromSignalsRequest(BaseModel):
    """Sinais textuais do Raio-X do canal para sugerir nicho/subnicho (match no catálogo completo)."""

    channel_title: str = Field("", max_length=500)
    channel_description: str = Field("", max_length=5000)
    topic_categories: List[str] = Field(default_factory=list, max_length=50)
    pillar_labels: List[str] = Field(default_factory=list, max_length=40)
    sample_titles: List[str] = Field(default_factory=list, max_length=80)
    sample_descriptions: List[str] = Field(default_factory=list, max_length=80)


class NicheMatchFromSignalsResponse(BaseModel):
    niche_id: int
    niche_name: str
    subniche_id: Optional[int] = None
    subniche_name: Optional[str] = None
    matched_by: str = Field(..., pattern="^(niche|subniche|opportunity_fallback)$")
    lexical_score: float = 0.0
    confidence: float = Field(..., ge=0.0, le=1.0)
    refined_by_llm: bool = False


# API Response wrappers
class NichesResponse(BaseModel):
    niches: List[NicheWithScore]
    total: int


class SubnichesResponse(BaseModel):
    subniches: List[SubnicheWithScore]
    total: int


class VideoFormatsResponse(BaseModel):
    formats: List[VideoFormat]
    total: int


class NicheExampleChannelsResponse(BaseModel):
    """Canais de exemplo por nicho (referência do curso)."""
    niche: str
    example_channels: List[str]


class NicheIntelligenceResponse(BaseModel):
    """Pacote de dados do nicho para o Wizard (RPM, canais, checklists). Vindo do banco."""
    niche_id: int
    name: str
    rpm_benchmark: Optional[float] = None
    example_channels: List[Dict[str, Any]] = Field(default_factory=list)  # [{"name": "...", "url": "..."}]
    optimization_rules: Optional[Dict[str, Any]] = None  # checklists título, tags, descrição, endscreens

    @field_validator("rpm_benchmark", mode="before")
    @classmethod
    def _rpm_to_plain_float(cls, v: Any) -> Optional[float]:
        """Garante JSON `rpm_benchmark: 15.0` (evita Decimal / estruturas espúrias no wire)."""
        if v is None:
            return None
        if isinstance(v, Decimal):
            return float(v)
        if isinstance(v, (int, float)):
            return float(v)
        if isinstance(v, str) and v.strip():
            try:
                return float(v)
            except ValueError:
                return None
        if isinstance(v, dict):
            inner = v.get("parsedValue", v.get("source"))
            if inner is not None:
                try:
                    return float(inner)
                except (TypeError, ValueError):
                    return None
        try:
            return float(v)
        except (TypeError, ValueError):
            return None


class NicheRpmBenchmarkResponse(BaseModel):
    """RPM de referência por nicho (dados do curso; uso em Pro/Descoberta)."""
    niche: str
    rpm_usd: float
    category: Optional[str] = None


# Launch roadmap (21 dias - Meu Lançamento, onboarding ativo)
class LaunchRoadmapTask(BaseModel):
    task_id: str
    day_number: int = 0
    title: str = ""
    label: Optional[str] = None  # alias para title (compat)
    description: Optional[str] = None
    status: str = "pending"  # pending | completed | skipped
    action_type: Optional[str] = None  # confirm | checklist | link | internal_link | api_check
    action_label: Optional[str] = None
    action_url: Optional[str] = None
    action_route: Optional[str] = None
    locked: bool = False  # true se tarefas anteriores não foram concluídas


class LaunchRoadmapPhase(BaseModel):
    phase_id: str
    title: str
    days_range: str  # ex: "1-7", "8-14", "15-21"
    tasks: List[LaunchRoadmapTask]


class LaunchRoadmapResponse(BaseModel):
    phases: List[LaunchRoadmapPhase]
    can_generate_content_plan: bool = False  # true quando Fase 2 (Estratégia) está completa
    content_plan_id: Optional[str] = None  # plano vinculado ao roadmap (Fase 3 = Dias 12-21)
    launch_id: Optional[str] = None  # id do lançamento ativo (para edição)
    launch_name: Optional[str] = None  # nome do lançamento ativo (para exibição/edição)
    target_market: str = "BR"  # BR (PT-BR) | GLOBAL (EN-US)
    script_locale: str = "pt-BR"  # idioma dos roteiros gerados
    suggested_global_seed_keywords: List[str] = []  # preencher apenas com fonte real (tendências BR vs Global). Nada mocado.
    optimizer_channel_ids: List[str] = []  # canais para otimização deste lançamento; vazio = todos os rastreados (global)


class LaunchRoadmapUpdateRequest(BaseModel):
    task_id: str = Field(..., min_length=1, max_length=64)
    status: str = Field(..., pattern="^(pending|completed|skipped)$")


class ChannelConfigChecklistSubItem(BaseModel):
    id: str
    title: str
    task_id: str
    status: str = "pending"


class ChannelConfigChecklistItem(BaseModel):
    item_id: str
    title: str
    task_id: Optional[str] = None
    status: Optional[str] = None
    sub_items: List["ChannelConfigChecklistSubItem"] = []


class ChannelConfigChecklistResponse(BaseModel):
    items: List[ChannelConfigChecklistItem]


class LaunchStateNicheRequest(BaseModel):
    """Salva apenas a escolha de nicho/subnicho no Meu Lançamento (sem gerar plano)."""
    niche_id: int = Field(..., description="ID do nicho escolhido no wizard")
    subniche_id: Optional[int] = Field(None, description="ID do subnicho (opcional)")


class LaunchCreateRequest(BaseModel):
    """Cria um novo lançamento."""
    name: Optional[str] = Field("Meu lançamento", max_length=200, description="Nome do lançamento")
    target_market: Optional[str] = Field("BR", pattern="^(?i)(national|global|br)$", description="Mercado alvo: BR/national (PT-BR) ou GLOBAL/global (EN-US)")
    script_locale: Optional[str] = Field(
        None,
        max_length=24,
        pattern=r"^[A-Za-z]{2,3}(-[A-Za-z0-9]{1,8})*$",
        description="Idioma do canal/roteiro (BCP-47), ex. pt-BR, fr-FR, hi, ja — independente do mercado de tendências",
    )
    optimizer_channel_ids: Optional[List[str]] = Field(
        None,
        description="IDs dos canais (YouTube) no otimizador; opcional na criação manual. Para preenchimento completo a partir de um canal, use POST .../bootstrap-from-channel.",
    )


class LaunchBootstrapFromChannelRequest(BaseModel):
    """Cria um lançamento completo a partir de um canal (server-side)."""

    channel_url_or_id: str = Field(..., min_length=1, max_length=500, description="URL ou ID/handle do canal")
    name: Optional[str] = Field(None, max_length=200, description="Nome do lançamento (opcional)")
    target_market: Optional[str] = Field("BR", pattern="^(?i)(national|global|br)$", description="Mercado alvo: BR ou GLOBAL")


class LaunchUpdateRequest(BaseModel):
    """Atualiza dados do lançamento."""
    name: Optional[str] = Field(None, max_length=200, description="Nome do lançamento")
    niche_id: Optional[int] = Field(None, description="ID do nicho")
    subniche_id: Optional[int] = Field(None, description="ID do subnicho")
    target_market: Optional[str] = Field(None, pattern="^(?i)(BR|GLOBAL)$", description="Mercado alvo: BR ou GLOBAL")
    script_locale: Optional[str] = Field(
        None,
        max_length=24,
        pattern=r"^[A-Za-z]{2,3}(-[A-Za-z0-9]{1,8})*$",
        description="Idioma do canal/roteiro (BCP-47); independente do nicho e do mercado de tendências",
    )
    optimizer_channel_ids: Optional[List[str]] = Field(None, description="IDs dos canais (YouTube) a usar no otimizador deste lançamento; vazio = todos os rastreados")


class LaunchListItem(BaseModel):
    """Item da lista de lançamentos do usuário."""
    id: str
    name: str
    niche_id: Optional[int] = None
    niche_name: Optional[str] = None
    subniche_id: Optional[int] = None
    subniche_name: Optional[str] = None
    content_plan_id: Optional[str] = None  # plano vinculado (Dias 9-18, Kit Viral)
    target_market: str = "BR"
    script_locale: str = "pt-BR"
    suggested_global_seed_keywords: List[str] = []  # quando target_market=GLOBAL (ex: finance, SaaS, biohacking)
    optimizer_channel_ids: List[str] = []  # canais para otimização deste lançamento; vazio = todos os rastreados
    created_at: datetime
    is_active: bool = False
    is_archived: bool = False
    status: str = "not_started"  # not_started | in_progress | completed
    progress_percentage: int = 0  # 0-100


class LaunchesListResponse(BaseModel):
    launches: List[LaunchListItem]
    active_launch_id: Optional[str] = None
    plan_limit: int = 1       # limite de slots do plano atual
    active_count: int = 0     # slots ocupados (não arquivados)


class LaunchLimitExceededError(BaseModel):
    """Retornado com HTTP 402 quando o limite de lançamentos do plano é atingido."""
    error_code: str = "LAUNCH_LIMIT_EXCEEDED"
    plan: str
    limit: int
    current: int
    upgrade_to: Optional[str] = Field(
        default=None,
        description="Próximo plano com checkout (creator/pro). Null no Pro no limite — Enterprise só por contato.",
    )


class ContentPlansResponse(BaseModel):
    plans: List[ContentPlan]
    total: int
    limit: int
    offset: int


class NicheScoreResponse(BaseModel):
    """Score de oportunidade de um nicho (último cálculo)."""

    niche_id: int
    score: float
    competition_score: float
    growth_score: float
    monetization_score: float
    outlier_rate: float
    avg_vph: float
    calculated_at: datetime


class TopOutlierVideo(BaseModel):
    """Resumo de vídeo outlier para exemplos no Starter."""

    id: str
    title: Optional[str] = None
    channel_id: str
    last_vph: Optional[float] = None
    total_views: Optional[int] = None
    published_at: Optional[datetime] = None
    thumbnail_url: Optional[str] = None

    class Config:
        from_attributes = True


class TopOutliersResponse(BaseModel):
    outliers: List[TopOutlierVideo]
    total: int


# --- Ideias de vídeo (geradas uma a uma por IA) ---
class VideoIdeaResponse(BaseModel):
    id: str
    title: str
    description: Optional[str] = None
    niche_id: Optional[int] = None
    subniche_id: Optional[int] = None
    selected_for_day: Optional[int] = None  # 9-18 se atribuído a um dia
    created_at: Optional[str] = None


class VideoIdeaGenerateRequest(BaseModel):
    """Gera 1, 2, 3... ideias (uma a uma por IA)."""
    niche: str = Field(..., min_length=1, description="Nome do nicho")
    subniche: str = Field(..., min_length=1, description="Nome do subnicho")
    niche_id: Optional[int] = None
    subniche_id: Optional[int] = None
    count: int = Field(1, ge=1, le=10, description="Quantas ideias gerar (1 a 10)")
    language: str = Field("pt-br", description="Idioma do conteúdo")


class VideoIdeaGenerateResponse(BaseModel):
    """Resposta ao gerar ideias: lista das ideias salvas + metadata da última geração."""
    ideas: List[VideoIdeaResponse]
    metadata: Optional[Dict[str, Any]] = None


class VideoIdeaSelectionUpdate(BaseModel):
    """Atribui a ideia a um dia (9-18) ou remove (null)."""
    selected_for_day: Optional[int] = Field(None, ge=9, le=18, description="Dia do roadmap (9-18) ou null para desatribuir")


# Kit Viral: draft standalone (Gerador de Conteúdo → Central do Kit, sem Meu Lançamento)
class KitDraftCreateRequest(BaseModel):
    """Cria um draft de kit no banco para uso na Central do Kit (sem launch)."""
    script: str = Field(..., min_length=1)
    formatted_script: Optional[str] = None
    narration_ready_text: Optional[str] = None
    niche: Optional[str] = None
    subniche: Optional[str] = None
    language: Optional[str] = None
    topic: Optional[str] = None


class KitDraftResponse(BaseModel):
    """Resposta da criação de draft de kit."""
    draft_id: str  # content_plan_id do plano draft


# Meu Lançamento: atualizar ideias/vídeos de um dia (9-18)
class PlanDayUpdateRequest(BaseModel):
    """Atualiza ideias e/ou vídeos de um dia do plano (3 ideias, 3 vídeos por dia)."""
    ideas: Optional[List[Dict[str, Any]]] = None  # lista de {title, description, viral_potential, ...}
    videos: Optional[List[Dict[str, Any]]] = None  # lista de {title, hook, script} (script pode ser string ou array)
