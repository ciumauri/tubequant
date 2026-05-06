from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import select, desc, and_, func
from sqlalchemy.orm import Session

from app.models.niche import (
    Niche, Subniche, NicheScore, SubnicheScore, VideoFormat, ContentPlan, UserProgress,
    UserLaunch, UserLaunchProgress, UserLaunchState, UserVideoIdea,
)
from app.models.user import User


class NicheRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, niche_id: int) -> Niche | None:
        stmt = select(Niche).where(Niche.id == niche_id)
        return self.db.scalar(stmt)

    def get_by_name(self, name: str) -> Niche | None:
        stmt = select(Niche).where(Niche.name == name)
        return self.db.scalar(stmt)

    def get_all(self) -> List[Niche]:
        stmt = select(Niche).order_by(Niche.name)
        return list(self.db.scalars(stmt).all())

    def create(self, niche: Niche) -> Niche:
        self.db.add(niche)
        self.db.commit()
        self.db.refresh(niche)
        return niche

    def update(self, niche: Niche) -> Niche:
        self.db.commit()
        self.db.refresh(niche)
        return niche

    def delete(self, niche: Niche) -> None:
        self.db.delete(niche)
        self.db.commit()


class SubnicheRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, subniche_id: int) -> Subniche | None:
        stmt = select(Subniche).where(Subniche.id == subniche_id)
        return self.db.scalar(stmt)

    def get_by_niche_id(self, niche_id: int) -> List[Subniche]:
        stmt = select(Subniche).where(Subniche.niche_id == niche_id).order_by(Subniche.name)
        return list(self.db.scalars(stmt).all())

    def get_by_name_and_niche(self, name: str, niche_id: int) -> Subniche | None:
        stmt = select(Subniche).where(
            and_(Subniche.name == name, Subniche.niche_id == niche_id)
        )
        return self.db.scalar(stmt)

    def get_by_name(self, name: str) -> Subniche | None:
        """First subniche with this name (any niche). For RPM/channels lookup by name."""
        stmt = select(Subniche).where(Subniche.name == name).limit(1)
        return self.db.scalar(stmt)

    def create(self, subniche: Subniche) -> Subniche:
        self.db.add(subniche)
        self.db.commit()
        self.db.refresh(subniche)
        return subniche

    def update(self, subniche: Subniche) -> Subniche:
        self.db.commit()
        self.db.refresh(subniche)
        return subniche

    def delete(self, subniche: Subniche) -> None:
        self.db.delete(subniche)
        self.db.commit()


class NicheScoreRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_latest_by_niche_id(self, niche_id: int) -> NicheScore | None:
        stmt = (
            select(NicheScore)
            .where(NicheScore.niche_id == niche_id)
            .order_by(desc(NicheScore.calculated_at))
            .limit(1)
        )
        return self.db.scalar(stmt)

    def get_all_latest(self) -> List[NicheScore]:
        # Get latest score for each niche (portable: subquery + join, no DISTINCT ON)
        subq = (
            select(NicheScore.niche_id, func.max(NicheScore.calculated_at).label("max_calc"))
            .group_by(NicheScore.niche_id)
            .subquery()
        )
        stmt = (
            select(NicheScore)
            .join(subq, and_(NicheScore.niche_id == subq.c.niche_id, NicheScore.calculated_at == subq.c.max_calc))
        )
        return list(self.db.scalars(stmt).all())

    def create(self, score: NicheScore) -> NicheScore:
        self.db.add(score)
        self.db.commit()
        self.db.refresh(score)
        return score

    def get_top_niches(self, limit: int = 10) -> List[NicheScore]:
        # Latest score per niche (portable), then sort by score and limit
        subq = (
            select(NicheScore.niche_id, func.max(NicheScore.calculated_at).label("max_calc"))
            .group_by(NicheScore.niche_id)
            .subquery()
        )
        stmt = (
            select(NicheScore)
            .join(subq, and_(NicheScore.niche_id == subq.c.niche_id, NicheScore.calculated_at == subq.c.max_calc))
            .order_by(desc(NicheScore.score))
            .limit(limit)
        )
        return list(self.db.scalars(stmt).all())


class SubnicheScoreRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_latest_by_subniche_id(self, subniche_id: int) -> SubnicheScore | None:
        stmt = (
            select(SubnicheScore)
            .where(SubnicheScore.subniche_id == subniche_id)
            .order_by(desc(SubnicheScore.calculated_at))
            .limit(1)
        )
        return self.db.scalar(stmt)

    def get_latest_by_niche_id(self, niche_id: int) -> List[SubnicheScore]:
        # Latest score per subniche (portable: subquery + join, no DISTINCT ON)
        subq = (
            select(SubnicheScore.subniche_id, func.max(SubnicheScore.calculated_at).label("max_calc"))
            .join(Subniche)
            .where(Subniche.niche_id == niche_id)
            .group_by(SubnicheScore.subniche_id)
            .subquery()
        )
        stmt = (
            select(SubnicheScore)
            .join(subq, and_(SubnicheScore.subniche_id == subq.c.subniche_id, SubnicheScore.calculated_at == subq.c.max_calc))
        )
        return list(self.db.scalars(stmt).all())

    def create(self, score: SubnicheScore) -> SubnicheScore:
        self.db.add(score)
        self.db.commit()
        self.db.refresh(score)
        return score

    def get_top_subniches(self, limit: int = 10, niche_id: Optional[int] = None) -> List[SubnicheScore]:
        # Latest score per subniche (portable: subquery + join)
        subq = (
            select(SubnicheScore.subniche_id, func.max(SubnicheScore.calculated_at).label("max_calc"))
            .join(Subniche)
            .group_by(SubnicheScore.subniche_id)
        )
        if niche_id:
            subq = subq.where(Subniche.niche_id == niche_id)
        subq = subq.subquery()
        stmt = (
            select(SubnicheScore)
            .join(subq, and_(SubnicheScore.subniche_id == subq.c.subniche_id, SubnicheScore.calculated_at == subq.c.max_calc))
            .order_by(desc(SubnicheScore.score))
            .limit(limit)
        )
        return list(self.db.scalars(stmt).all())


class VideoFormatRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, format_id: int) -> VideoFormat | None:
        stmt = select(VideoFormat).where(VideoFormat.id == format_id)
        return self.db.scalar(stmt)

    def get_by_subniche_id(self, subniche_id: int) -> List[VideoFormat]:
        stmt = select(VideoFormat).where(VideoFormat.subniche_id == subniche_id).order_by(VideoFormat.name)
        return list(self.db.scalars(stmt).all())

    def get_by_niche_id(self, niche_id: int) -> List[VideoFormat]:
        stmt = select(VideoFormat).where(VideoFormat.niche_id == niche_id).order_by(VideoFormat.name)
        return list(self.db.scalars(stmt).all())

    def create(self, video_format: VideoFormat) -> VideoFormat:
        self.db.add(video_format)
        self.db.commit()
        self.db.refresh(video_format)
        return video_format

    def update(self, video_format: VideoFormat) -> VideoFormat:
        self.db.commit()
        self.db.refresh(video_format)
        return video_format

    def delete(self, video_format: VideoFormat) -> None:
        self.db.delete(video_format)
        self.db.commit()


class ContentPlanRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, plan_id: str) -> ContentPlan | None:
        stmt = select(ContentPlan).where(ContentPlan.id == plan_id)
        return self.db.scalar(stmt)

    def count_by_user_id(self, user_id: str) -> int:
        stmt = select(func.count()).select_from(ContentPlan).where(ContentPlan.user_id == user_id)
        return self.db.scalar(stmt) or 0

    def get_by_user_id(
        self, user_id: str, limit: Optional[int] = None, offset: int = 0
    ) -> List[ContentPlan]:
        stmt = (
            select(ContentPlan)
            .where(ContentPlan.user_id == user_id)
            .order_by(desc(ContentPlan.created_at))
        )
        if offset:
            stmt = stmt.offset(offset)
        if limit is not None:
            stmt = stmt.limit(limit)
        return list(self.db.scalars(stmt).all())

    def create(self, content_plan: ContentPlan) -> ContentPlan:
        self.db.add(content_plan)
        self.db.commit()
        self.db.refresh(content_plan)
        return content_plan

    def update(self, content_plan: ContentPlan) -> ContentPlan:
        self.db.commit()
        self.db.refresh(content_plan)
        return content_plan

    def delete(self, content_plan: ContentPlan) -> None:
        self.db.delete(content_plan)
        self.db.commit()


class UserProgressRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_user_and_plan(self, user_id: str, plan_id: str) -> List[UserProgress]:
        stmt = (
            select(UserProgress)
            .where(and_(UserProgress.user_id == user_id, UserProgress.plan_id == plan_id))
            .order_by(UserProgress.step)
        )
        return list(self.db.scalars(stmt).all())

    def get_by_user_plan_step(self, user_id: str, plan_id: str, step: str) -> UserProgress | None:
        stmt = (
            select(UserProgress)
            .where(
                and_(
                    UserProgress.user_id == user_id,
                    UserProgress.plan_id == plan_id,
                    UserProgress.step == step
                )
            )
        )
        return self.db.scalar(stmt)

    def create_or_update(self, progress: UserProgress) -> UserProgress:
        existing = self.get_by_user_plan_step(
            str(progress.user_id), str(progress.plan_id), progress.step
        )
        
        if existing:
            existing.status = progress.status
            existing.updated_at = datetime.now(timezone.utc)
            self.db.commit()
            self.db.refresh(existing)
            return existing
        else:
            self.db.add(progress)
            self.db.commit()
            self.db.refresh(progress)
            return progress

    def get_completion_rate(self, user_id: str, plan_id: str) -> float:
        stmt = select(UserProgress).where(
            and_(UserProgress.user_id == user_id, UserProgress.plan_id == plan_id)
        )
        all_progress = list(self.db.scalars(stmt).all())
        
        if not all_progress:
            return 0.0
        
        completed = sum(1 for p in all_progress if p.status == "completed")
        return (completed / len(all_progress)) * 100


class UserLaunchRepository:
    """Lançamentos do usuário (múltiplos por usuário)."""

    def __init__(self, db: Session):
        self.db = db

    def list_by_user(self, user_id: str) -> List[UserLaunch]:
        from uuid import UUID
        uid = UUID(user_id) if isinstance(user_id, str) else user_id
        stmt = (
            select(UserLaunch)
            .where(UserLaunch.user_id == uid)
            .order_by(desc(UserLaunch.created_at))
        )
        return list(self.db.scalars(stmt).all())

    def count_active(self, user_id: str) -> int:
        """Conta lançamentos não arquivados (slots ocupados)."""
        from uuid import UUID
        uid = UUID(user_id) if isinstance(user_id, str) else user_id
        stmt = (
            select(func.count())
            .select_from(UserLaunch)
            .where(UserLaunch.user_id == uid, UserLaunch.is_archived == False)  # noqa: E712
        )
        return self.db.scalar(stmt) or 0

    def archive(self, launch_id: str, user_id: str) -> Optional[UserLaunch]:
        """Arquiva um lançamento, liberando o slot do plano."""
        launch = self.get_by_id(launch_id, user_id)
        if not launch:
            return None
        launch.is_archived = True
        self.db.commit()
        self.db.refresh(launch)
        return launch

    def unarchive(self, launch_id: str, user_id: str) -> Optional[UserLaunch]:
        """Desarquiva um lançamento (volta a ocupar um slot do plano)."""
        launch = self.get_by_id(launch_id, user_id)
        if not launch:
            return None
        launch.is_archived = False
        self.db.commit()
        self.db.refresh(launch)
        return launch

    def create(
        self,
        user_id: str,
        name: str = "Meu lançamento",
        target_market: str = "BR",
        script_locale: str | None = None,
    ) -> UserLaunch:
        from uuid import UUID
        uid = UUID(user_id) if isinstance(user_id, str) else user_id
        locale = script_locale if script_locale else ("en-US" if (target_market or "").upper() == "GLOBAL" else "pt-BR")
        launch = UserLaunch(user_id=uid, name=name, target_market=target_market, script_locale=locale)
        self.db.add(launch)
        self.db.commit()
        self.db.refresh(launch)
        return launch

    def get_by_id(self, launch_id: str, user_id: Optional[str] = None) -> Optional[UserLaunch]:
        from uuid import UUID
        lid = UUID(launch_id) if isinstance(launch_id, str) else launch_id
        stmt = select(UserLaunch).where(UserLaunch.id == lid)
        if user_id:
            uid = UUID(user_id) if isinstance(user_id, str) else user_id
            stmt = stmt.where(UserLaunch.user_id == uid)
        return self.db.scalar(stmt)

    def get_by_content_plan_id(self, user_id: str, content_plan_id: str) -> Optional[UserLaunch]:
        """Retorna o launch que está vinculado ao plano de conteúdo (para obter script_locale)."""
        from uuid import UUID
        uid = UUID(user_id) if isinstance(user_id, str) else user_id
        pid = UUID(content_plan_id) if isinstance(content_plan_id, str) else content_plan_id
        stmt = select(UserLaunch).where(
            UserLaunch.user_id == uid,
            UserLaunch.content_plan_id == pid,
        )
        return self.db.scalar(stmt)

    def update(self, launch: UserLaunch) -> UserLaunch:
        self.db.commit()
        self.db.refresh(launch)
        return launch

    def delete(self, launch: UserLaunch) -> None:
        self.db.delete(launch)
        self.db.commit()


class UserLaunchProgressRepository:
    """Progresso no roadmap de 21 dias, por launch (usa launch_id)."""

    def __init__(self, db: Session):
        self.db = db

    def _resolve_launch_id(self, user_id: str) -> Optional[str]:
        """Resolve user_id -> launch_id via active_launch. Retorna None se não houver launch."""
        state_repo = UserLaunchStateRepository(self.db)
        state = state_repo.get_by_user_id(user_id)
        if state and state.active_launch_id:
            return str(state.active_launch_id)
        launch_repo = UserLaunchRepository(self.db)
        launches = launch_repo.list_by_user(user_id)
        if launches:
            return str(launches[0].id)
        return None

    def get_by_launch_id(self, launch_id: str) -> List[UserLaunchProgress]:
        from uuid import UUID
        lid = UUID(launch_id) if isinstance(launch_id, str) else launch_id
        stmt = select(UserLaunchProgress).where(UserLaunchProgress.launch_id == lid)
        return list(self.db.scalars(stmt).all())

    def delete_all_by_launch_id(self, launch_id: str) -> int:
        """Remove todo o progresso do lançamento. Retorna quantidade removida."""
        from uuid import UUID
        lid = UUID(launch_id) if isinstance(launch_id, str) else launch_id
        stmt = select(UserLaunchProgress).where(UserLaunchProgress.launch_id == lid)
        rows = list(self.db.scalars(stmt).all())
        for r in rows:
            self.db.delete(r)
        self.db.commit()
        return len(rows)

    def get_status_map(self, user_id: str) -> dict[str, str]:
        """Retorna um dict task_id -> status para o launch ativo do usuário."""
        launch_id = self._resolve_launch_id(user_id)
        if not launch_id:
            return {}
        rows = self.get_by_launch_id(launch_id)
        return {str(r.task_id): r.status for r in rows}

    def upsert(self, user_id: str, task_id: str, status: str) -> Optional[UserLaunchProgress]:
        from uuid import UUID

        launch_id = self._resolve_launch_id(user_id)
        if not launch_id:
            return None
        lid = UUID(launch_id) if isinstance(launch_id, str) else launch_id
        stmt = select(UserLaunchProgress).where(
            and_(UserLaunchProgress.launch_id == lid, UserLaunchProgress.task_id == task_id)
        )
        row = self.db.scalar(stmt)
        if row:
            row.status = status
            row.updated_at = datetime.now(timezone.utc)
            self.db.commit()
            self.db.refresh(row)
            return row
        new_row = UserLaunchProgress(launch_id=lid, task_id=task_id, status=status)
        self.db.add(new_row)
        self.db.commit()
        self.db.refresh(new_row)
        return new_row


class UserLaunchStateRepository:
    """Estado do lançamento: active_launch_id aponta para o lançamento ativo."""

    def __init__(self, db: Session):
        self.db = db

    def get_by_user_id(self, user_id: str) -> Optional[UserLaunchState]:
        from uuid import UUID
        uid = UUID(user_id) if isinstance(user_id, str) else user_id
        stmt = select(UserLaunchState).where(UserLaunchState.user_id == uid)
        return self.db.scalar(stmt)

    def set_active_launch(self, user_id: str, launch_id: str) -> UserLaunchState:
        """Define o lançamento ativo do usuário."""
        from uuid import UUID
        uid = UUID(user_id) if isinstance(user_id, str) else user_id
        lid = UUID(launch_id) if isinstance(launch_id, str) else launch_id
        launch = self.db.get(UserLaunch, lid)
        sync_plan = launch.content_plan_id if launch else None
        sync_niche = launch.niche_id if launch else None
        sync_sub = launch.subniche_id if launch else None
        row = self.get_by_user_id(user_id)
        if row:
            row.active_launch_id = lid
            row.content_plan_id = sync_plan
            row.niche_id = int(sync_niche) if sync_niche is not None else None
            row.subniche_id = int(sync_sub) if sync_sub is not None else None
            row.updated_at = datetime.now(timezone.utc)
            self.db.commit()
            self.db.refresh(row)
            return row
        new_row = UserLaunchState(
            user_id=uid,
            active_launch_id=lid,
            content_plan_id=sync_plan,
            niche_id=int(sync_niche) if sync_niche is not None else None,
            subniche_id=int(sync_sub) if sync_sub is not None else None,
        )
        self.db.add(new_row)
        self.db.commit()
        self.db.refresh(new_row)
        return new_row

    def set_content_plan(self, user_id: str, content_plan_id: Optional[str]) -> UserLaunchState:
        from uuid import UUID
        uid = UUID(user_id) if isinstance(user_id, str) else user_id
        plan_uuid = UUID(content_plan_id) if content_plan_id else None
        row = self.get_by_user_id(user_id)
        if row:
            row.content_plan_id = plan_uuid
            row.updated_at = datetime.now(timezone.utc)
            self.db.commit()
            self.db.refresh(row)
            return row
        new_row = UserLaunchState(user_id=uid, content_plan_id=plan_uuid)
        self.db.add(new_row)
        self.db.commit()
        self.db.refresh(new_row)
        return new_row

    def set_niche(self, user_id: str, niche_id: int, subniche_id: Optional[int] = None) -> UserLaunchState:
        """Salva a escolha de nicho/subnicho no launch ativo (e em state para legado). Cria launch se não existir."""
        from uuid import UUID
        uid = UUID(user_id) if isinstance(user_id, str) else user_id
        row = self.get_by_user_id(user_id)
        launch_repo = UserLaunchRepository(self.db)
        launches = launch_repo.list_by_user(user_id)
        if not launches and not row:
            # Usuário sem launch: criar um e associar
            launch = launch_repo.create(user_id, "Meu lançamento")
            launch.niche_id = niche_id
            launch.subniche_id = subniche_id
            launch_repo.update(launch)
            new_row = UserLaunchState(user_id=uid, active_launch_id=launch.id, niche_id=niche_id, subniche_id=subniche_id)
            self.db.add(new_row)
            self.db.commit()
            self.db.refresh(new_row)
            return new_row
        if not launches and row:
            launch = launch_repo.create(user_id, "Meu lançamento")
            launch.niche_id = niche_id
            launch.subniche_id = subniche_id
            launch_repo.update(launch)
            row.active_launch_id = launch.id
            row.niche_id = niche_id
            row.subniche_id = subniche_id
            row.updated_at = datetime.now(timezone.utc)
            self.db.commit()
            self.db.refresh(row)
            return row
        if row:
            row.niche_id = niche_id
            row.subniche_id = subniche_id
            row.updated_at = datetime.now(timezone.utc)
            self.db.commit()
            self.db.refresh(row)
            launch_id = row.active_launch_id or (launches[0].id if launches else None)
            if launch_id:
                launch = self.db.get(UserLaunch, launch_id)
                if launch:
                    launch.niche_id = niche_id
                    launch.subniche_id = subniche_id
                    launch.updated_at = datetime.now(timezone.utc)
                    self.db.commit()
            return row
        new_row = UserLaunchState(user_id=uid, niche_id=niche_id, subniche_id=subniche_id)
        self.db.add(new_row)
        self.db.commit()
        self.db.refresh(new_row)
        return new_row

    def reset_niche_and_plan(self, user_id: str) -> Optional[UserLaunchState]:
        """Limpa nicho, subnicho, plano e todo o progresso do launch ativo. Permite recomeçar do zero."""
        row = self.get_by_user_id(user_id)
        if row:
            if row.active_launch_id:
                launch_id_str = str(row.active_launch_id)
                progress_repo = UserLaunchProgressRepository(self.db)
                progress_repo.delete_all_by_launch_id(launch_id_str)
                from app.repositories.outlier_favorite_repository import OutlierFavoriteRepository, ValidationProgressRepository
                fav_repo = OutlierFavoriteRepository(self.db)
                fav_repo.delete_all_by_launch_id(launch_id_str)
                val_repo = ValidationProgressRepository(self.db)
                val_repo.delete_by_launch_id(launch_id_str)
                launch = self.db.get(UserLaunch, row.active_launch_id)
                if launch:
                    launch.niche_id = None
                    launch.subniche_id = None
                    launch.content_plan_id = None
                    launch.updated_at = datetime.now(timezone.utc)
            row.niche_id = None
            row.subniche_id = None
            row.content_plan_id = None
            row.updated_at = datetime.now(timezone.utc)
            self.db.commit()
            self.db.refresh(row)
            return row
        return None


class UserVideoIdeaRepository:
    """Ideias de vídeo geradas uma a uma (IA). Usuário gera 1, 2, 3... e depois seleciona para os dias 9-18."""

    def __init__(self, db: Session):
        self.db = db

    def create(self, idea: UserVideoIdea) -> UserVideoIdea:
        self.db.add(idea)
        self.db.commit()
        self.db.refresh(idea)
        return idea

    def get_by_id(self, idea_id: str, user_id: str) -> Optional[UserVideoIdea]:
        from uuid import UUID
        uid = UUID(user_id) if isinstance(user_id, str) else user_id
        iid = UUID(idea_id) if isinstance(idea_id, str) else idea_id
        stmt = select(UserVideoIdea).where(
            and_(UserVideoIdea.id == iid, UserVideoIdea.user_id == uid)
        )
        return self.db.scalar(stmt)

    def list_by_user(
        self,
        user_id: str,
        limit: int = 100,
        offset: int = 0,
        selected_only: bool = False,
    ) -> List[UserVideoIdea]:
        from uuid import UUID
        uid = UUID(user_id) if isinstance(user_id, str) else user_id
        stmt = (
            select(UserVideoIdea)
            .where(UserVideoIdea.user_id == uid)
            .order_by(desc(UserVideoIdea.created_at))
            .limit(limit)
            .offset(offset)
        )
        if selected_only:
            stmt = stmt.where(UserVideoIdea.selected_for_day.isnot(None))
        return list(self.db.scalars(stmt).all())

    def count_by_user(self, user_id: str) -> int:
        from uuid import UUID
        uid = UUID(user_id) if isinstance(user_id, str) else user_id
        stmt = select(func.count()).select_from(UserVideoIdea).where(UserVideoIdea.user_id == uid)
        return self.db.scalar(stmt) or 0

    def set_selected_for_day(self, idea_id: str, user_id: str, day: Optional[int]) -> Optional[UserVideoIdea]:
        """Atribui a ideia a um dia (9-18) ou remove (day=None)."""
        idea = self.get_by_id(idea_id, user_id)
        if not idea:
            return None
        if day is not None and (day < 9 or day > 18):
            return None
        idea.selected_for_day = day
        self.db.commit()
        self.db.refresh(idea)
        return idea

    def clear_selection_for_day(self, user_id: str, day: int) -> None:
        """Remove qualquer ideia atribuída a este dia (para reassign)."""
        from uuid import UUID
        uid = UUID(user_id) if isinstance(user_id, str) else user_id
        stmt = select(UserVideoIdea).where(
            and_(UserVideoIdea.user_id == uid, UserVideoIdea.selected_for_day == day)
        )
        for row in self.db.scalars(stmt).all():
            row.selected_for_day = None
        self.db.commit()

    def get_selection_map(self, user_id: str) -> dict[int, str]:
        """Retorna dict day_number -> idea_id para os dias 9-18."""
        ideas = self.list_by_user(user_id, limit=500)
        return {
            int(r.selected_for_day): str(r.id)
            for r in ideas
            if r.selected_for_day is not None
        }
