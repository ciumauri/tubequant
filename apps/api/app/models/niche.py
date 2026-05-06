import uuid

from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, BigInteger, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base
from app.core.db_compat import CompatUUID


class Niche(Base):
    """Nichos de conteúdo para o Starter AI (segmentos do sistema). Não confundir com categoria YouTube."""

    __tablename__ = "niches"

    id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False, unique=True)
    category = Column(String(100), nullable=True)  # Agrupamento interno (ex: "Tecnologia"). Não é youtube_category_id.
    description = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    rpm_benchmark = Column(Float, nullable=True)  # RPM de referência (curso/dados)
    example_channels = Column(Text, nullable=True)  # JSON: [{"name": "...", "url": "..."}]
    optimization_rules = Column(Text, nullable=True)  # JSON: checklists de otimização do nicho

    # Relationships
    subniches = relationship("Subniche", back_populates="niche", cascade="all, delete-orphan")
    niche_scores = relationship("NicheScore", back_populates="niche", cascade="all, delete-orphan")
    video_formats = relationship("VideoFormat", back_populates="niche", cascade="all, delete-orphan")
    content_plans = relationship("ContentPlan", back_populates="niche", cascade="all, delete-orphan")


class Subniche(Base):
    """Subnichos específicos dentro de um nicho."""

    __tablename__ = "subniches"

    id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    niche_id = Column(BigInteger, ForeignKey("niches.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    rpm_benchmark = Column(Float, nullable=True)  # RPM de referência (curso/dados)
    example_channels = Column(Text, nullable=True)  # JSON: [{"name": "...", "url": "..."}]

    # Relationships
    niche = relationship("Niche", back_populates="subniches")
    subniche_scores = relationship("SubnicheScore", back_populates="subniche", cascade="all, delete-orphan")
    video_formats = relationship("VideoFormat", back_populates="subniche", cascade="all, delete-orphan")
    content_plans = relationship("ContentPlan", back_populates="subniche", cascade="all, delete-orphan")

    __table_args__ = (UniqueConstraint("niche_id", "name", name="uq_niche_subniche_name"),)


class NicheScore(Base):
    """Scores de oportunidade para nichos (calculados periodicamente)."""

    __tablename__ = "niche_scores"

    id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    niche_id = Column(BigInteger, ForeignKey("niches.id", ondelete="CASCADE"), nullable=False, index=True)
    score = Column(Float, nullable=False)  # 0-100
    competition_score = Column(Float, nullable=False)  # 0-100 (invertido: menor = melhor)
    growth_score = Column(Float, nullable=False)  # 0-100
    monetization_score = Column(Float, nullable=False)  # 0-100
    outlier_rate = Column(Float, nullable=False, default=0.0)  # percentual de outliers
    avg_vph = Column(Float, nullable=False, default=0.0)  # views por hora média
    calculated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    # Relationships
    niche = relationship("Niche", back_populates="niche_scores")


class SubnicheScore(Base):
    """Scores de oportunidade para subnichos (calculados periodicamente)."""

    __tablename__ = "subniche_scores"

    id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    subniche_id = Column(BigInteger, ForeignKey("subniches.id", ondelete="CASCADE"), nullable=False, index=True)
    score = Column(Float, nullable=False)  # 0-100
    competition_score = Column(Float, nullable=False)  # 0-100 (invertido: menor = melhor)
    growth_score = Column(Float, nullable=False)  # 0-100
    monetization_score = Column(Float, nullable=False)  # 0-100
    outlier_rate = Column(Float, nullable=False, default=0.0)  # percentual de outliers
    avg_vph = Column(Float, nullable=False, default=0.0)  # views por hora média
    calculated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    # Relationships
    subniche = relationship("Subniche", back_populates="subniche_scores")


class VideoFormat(Base):
    """Templates de formatos de vídeo para subnichos."""

    __tablename__ = "video_formats"

    id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    subniche_id = Column(BigInteger, ForeignKey("subniches.id", ondelete="CASCADE"), nullable=True, index=True)
    niche_id = Column(BigInteger, ForeignKey("niches.id", ondelete="CASCADE"), nullable=True, index=True)
    name = Column(String(255), nullable=False)
    hook_template = Column(Text, nullable=True)
    structure_json = Column(Text, nullable=True)  # JSON com estrutura do vídeo
    recommended_duration_seconds = Column(BigInteger, nullable=True)
    thumbnail_rules = Column(Text, nullable=True)  # JSON com regras de thumbnail
    cta_template = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    # Relationships
    niche = relationship("Niche", back_populates="video_formats")
    subniche = relationship("Subniche", back_populates="video_formats")


class ContentPlan(Base):
    """Planos de conteúdo gerados para usuários."""

    __tablename__ = "content_plans"

    id = Column(CompatUUID(), primary_key=True, default=uuid.uuid4)
    user_id = Column(CompatUUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    niche_id = Column(BigInteger, ForeignKey("niches.id", ondelete="CASCADE"), nullable=False, index=True)
    subniche_id = Column(BigInteger, ForeignKey("subniches.id", ondelete="CASCADE"), nullable=True, index=True)
    period_days = Column(BigInteger, nullable=False, default=21)
    plan_json = Column(Text, nullable=True)  # JSON com o plano detalhado
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    # Relationships
    user = relationship("User", back_populates="content_plans")
    niche = relationship("Niche", back_populates="content_plans")
    subniche = relationship("Subniche", back_populates="content_plans")
    user_progress = relationship("UserProgress", back_populates="content_plan", cascade="all, delete-orphan")


class UserProgress(Base):
    """Progresso do usuário em um plano de conteúdo."""

    __tablename__ = "user_progress"

    id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    user_id = Column(CompatUUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    plan_id = Column(CompatUUID(), ForeignKey("content_plans.id", ondelete="CASCADE"), nullable=False, index=True)
    step = Column(String(255), nullable=False)
    status = Column(String(50), nullable=False, default="pending")  # pending, completed, skipped
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())

    # Relationships
    user = relationship("User")
    content_plan = relationship("ContentPlan", back_populates="user_progress")

    __table_args__ = (UniqueConstraint("user_id", "plan_id", "step", name="uq_user_plan_step"),)


class UserLaunch(Base):
    """Lançamento de canal do usuário (múltiplos por usuário)."""

    __tablename__ = "user_launches"

    id = Column(CompatUUID(), primary_key=True, default=uuid.uuid4)
    user_id = Column(CompatUUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(200), nullable=False, server_default="Meu lançamento")
    niche_id = Column(BigInteger, ForeignKey("niches.id", ondelete="SET NULL"), nullable=True, index=True)
    subniche_id = Column(BigInteger, ForeignKey("subniches.id", ondelete="SET NULL"), nullable=True, index=True)
    content_plan_id = Column(CompatUUID(), ForeignKey("content_plans.id", ondelete="SET NULL"), nullable=True, index=True)
    # is_archived: True = slot liberado (não conta no limite do plano)
    is_archived = Column(Boolean, nullable=False, default=False, server_default="false")
    # Mercado alvo: BR = Brasil (volume), GLOBAL = CPM alto (USA/UK)
    target_market = Column(String(20), nullable=False, default="BR", server_default="BR")
    script_locale = Column(String(24), nullable=False, default="pt-BR", server_default="pt-BR")
    # IDs dos canais (YouTube channel_id) usados pelo otimizador para este lançamento. Null/[] = usar todos os canais rastreados (global).
    optimizer_channel_ids = Column(JSON, nullable=True)  # lista de channel_id (YouTube) para otimização deste lançamento
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())

    niche = relationship("Niche")
    subniche = relationship("Subniche")


class UserLaunchProgress(Base):
    """Progresso no roadmap de 21 dias, por launch."""

    __tablename__ = "user_launch_progress"

    launch_id = Column(CompatUUID(), ForeignKey("user_launches.id", ondelete="CASCADE"), primary_key=True)
    task_id = Column(String(64), primary_key=True)
    status = Column(String(20), nullable=False, default="pending", server_default="pending")
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())


class UserLaunchOutlierFavorite(Base):
    """Vídeo outlier favoritado pelo usuário (Dia 1 - Tarefa 1.3)."""

    __tablename__ = "user_launch_outlier_favorites"

    id = Column(CompatUUID(), primary_key=True, default=uuid.uuid4)
    user_id = Column(CompatUUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    launch_id = Column(CompatUUID(), ForeignKey("user_launches.id", ondelete="CASCADE"), nullable=False, index=True)
    video_id = Column(String(16), nullable=False)
    title = Column(String(500), nullable=True)
    title_translated = Column(String(500), nullable=True)  # Tradução para exibição (ex: EN -> PT-BR)
    thumbnail_url = Column(String(500), nullable=True)
    channel_title = Column(String(255), nullable=True)
    view_count_text = Column(String(100), nullable=True)
    published_time_text = Column(String(100), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())


class UserLaunchKeywordFavorite(Base):
    """Keyword favoritada pelo usuário no Keyword Analyzer (Dia 1 - Tarefa 1.2)."""

    __tablename__ = "user_launch_keyword_favorites"

    id = Column(CompatUUID(), primary_key=True, default=uuid.uuid4)
    user_id = Column(CompatUUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    launch_id = Column(CompatUUID(), ForeignKey("user_launches.id", ondelete="CASCADE"), nullable=False, index=True)
    keyword = Column(String(255), nullable=False)
    volume_score = Column(Integer, nullable=True)
    trend = Column(String(20), nullable=True)
    frequency = Column(Integer, nullable=True)
    trends_score = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    __table_args__ = (UniqueConstraint("user_id", "launch_id", "keyword", name="uq_user_launch_keyword"),)


class UserLaunchValidationProgress(Base):
    """Progresso da validação Dia 1 (alert viewed, searches count)."""

    __tablename__ = "user_launch_validation_progress"

    launch_id = Column(CompatUUID(), ForeignKey("user_launches.id", ondelete="CASCADE"), primary_key=True)
    alert_viewed = Column(Boolean, nullable=False, default=False, server_default="false")
    searches_count = Column(Integer, nullable=False, default=0, server_default="0")
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())


class UserLaunchState(Base):
    """Estado do lançamento: active_launch_id aponta para o lançamento ativo. Legado: niche_id/content_plan_id."""

    __tablename__ = "user_launch_state"

    user_id = Column(CompatUUID(), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    active_launch_id = Column(CompatUUID(), ForeignKey("user_launches.id", ondelete="SET NULL"), nullable=True, index=True)
    content_plan_id = Column(CompatUUID(), ForeignKey("content_plans.id", ondelete="SET NULL"), nullable=True, index=True)
    niche_id = Column(BigInteger, ForeignKey("niches.id", ondelete="SET NULL"), nullable=True, index=True)
    subniche_id = Column(BigInteger, ForeignKey("subniches.id", ondelete="SET NULL"), nullable=True, index=True)
    current_day = Column(BigInteger().with_variant(Integer, "sqlite"), nullable=False, default=1, server_default="1")
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())


class UserVideoIdea(Base):
    """Ideia de vídeo gerada por IA (uma a uma). Usuário pode gerar 1, 2, 3... e depois selecionar as melhores para os 10 dias de geração de vídeos."""

    __tablename__ = "user_video_ideas"

    id = Column(CompatUUID(), primary_key=True, default=uuid.uuid4)
    user_id = Column(CompatUUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(500), nullable=False)
    description = Column(Text, nullable=True)  # Por que essa ideia funciona (estilo TubeMagic)
    niche_id = Column(BigInteger, ForeignKey("niches.id", ondelete="SET NULL"), nullable=True, index=True)
    subniche_id = Column(BigInteger, ForeignKey("subniches.id", ondelete="SET NULL"), nullable=True, index=True)
    selected_for_day = Column(BigInteger().with_variant(Integer, "sqlite"), nullable=True)  # 9-18 se atribuído a um dia do roadmap
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
