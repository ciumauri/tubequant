"""Testes para repositórios de niche."""
import pytest
from datetime import datetime, timezone
from sqlalchemy.orm import Session

from app.repositories.niche_repository import (
    NicheRepository,
    SubnicheRepository,
    NicheScoreRepository,
    SubnicheScoreRepository,
    VideoFormatRepository,
    ContentPlanRepository,
    UserProgressRepository
)
from app.models.niche import Niche, Subniche, NicheScore, SubnicheScore, VideoFormat, ContentPlan, UserProgress
from app.models.user import User
import uuid


# Usar o fixture db_session do conftest.py


@pytest.fixture
def test_user(db_session):
    """Usuário de teste."""
    from app.models.user import UserRole
    user = User(
        id=uuid.uuid4(),
        email="test@example.com",
        password_hash="hash",
        role=UserRole.USER
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def test_niche(db_session):
    """Nicho de teste."""
    niche = Niche(
        name="Technology",
        category="Tech",
        description="Technology niche"
    )
    db_session.add(niche)
    db_session.commit()
    db_session.refresh(niche)
    return niche


class TestNicheRepository:
    """Testes para NicheRepository."""
    
    def test_get_by_id(self, db_session, test_niche):
        """Testa obtenção de niche por ID."""
        repo = NicheRepository(db_session)
        result = repo.get_by_id(test_niche.id)
        
        assert result is not None
        assert result.id == test_niche.id
        assert result.name == "Technology"
    
    def test_get_by_id_not_found(self, db_session):
        """Testa obtenção de niche inexistente."""
        repo = NicheRepository(db_session)
        result = repo.get_by_id(99999)
        
        assert result is None
    
    def test_get_by_name(self, db_session, test_niche):
        """Testa obtenção de niche por nome."""
        repo = NicheRepository(db_session)
        result = repo.get_by_name("Technology")
        
        assert result is not None
        assert result.name == "Technology"
    
    def test_get_all(self, db_session, test_niche):
        """Testa listagem de todos os nichos."""
        repo = NicheRepository(db_session)
        result = repo.get_all()
        
        assert isinstance(result, list)
        assert len(result) >= 1
    
    def test_create(self, db_session):
        """Testa criação de niche."""
        repo = NicheRepository(db_session)
        niche = Niche(
            name="Gaming",
            category="Games",
            description="Gaming niche"
        )
        result = repo.create(niche)
        
        assert result.id is not None
        assert result.name == "Gaming"
    
    def test_update(self, db_session, test_niche):
        """Testa atualização de niche."""
        repo = NicheRepository(db_session)
        test_niche.description = "Updated description"
        result = repo.update(test_niche)
        
        assert result.description == "Updated description"
    
    def test_delete(self, db_session, test_niche):
        """Testa exclusão de niche."""
        repo = NicheRepository(db_session)
        niche_id = test_niche.id
        repo.delete(test_niche)
        
        result = repo.get_by_id(niche_id)
        assert result is None


class TestSubnicheRepository:
    """Testes para SubnicheRepository."""
    
    def test_get_by_id(self, db_session, test_niche):
        """Testa obtenção de subniche por ID."""
        subniche = Subniche(
            niche_id=test_niche.id,
            name="Programming",
            description="Programming subniche"
        )
        db_session.add(subniche)
        db_session.commit()
        db_session.refresh(subniche)
        
        repo = SubnicheRepository(db_session)
        result = repo.get_by_id(subniche.id)
        
        assert result is not None
        assert result.name == "Programming"
    
    def test_get_by_niche_id(self, db_session, test_niche):
        """Testa obtenção de subnichos por niche_id."""
        subniche = Subniche(
            niche_id=test_niche.id,
            name="AI",
            description="AI subniche"
        )
        db_session.add(subniche)
        db_session.commit()
        
        repo = SubnicheRepository(db_session)
        result = repo.get_by_niche_id(test_niche.id)
        
        assert isinstance(result, list)
        assert len(result) >= 1
    
    def test_get_by_name_and_niche(self, db_session, test_niche):
        """Testa obtenção de subniche por nome e niche."""
        subniche = Subniche(
            niche_id=test_niche.id,
            name="Machine Learning",
            description="ML subniche"
        )
        db_session.add(subniche)
        db_session.commit()
        
        repo = SubnicheRepository(db_session)
        result = repo.get_by_name_and_niche("Machine Learning", test_niche.id)
        
        assert result is not None
        assert result.name == "Machine Learning"
    
    def test_create(self, db_session, test_niche):
        """Testa criação de subniche."""
        repo = SubnicheRepository(db_session)
        subniche = Subniche(
            niche_id=test_niche.id,
            name="Data Science",
            description="Data Science subniche"
        )
        result = repo.create(subniche)
        
        assert result.id is not None
        assert result.name == "Data Science"
    
    def test_update(self, db_session, test_niche):
        """Testa atualização de subniche."""
        subniche = Subniche(
            niche_id=test_niche.id,
            name="Cloud Computing",
            description="Cloud subniche"
        )
        db_session.add(subniche)
        db_session.commit()
        db_session.refresh(subniche)
        
        repo = SubnicheRepository(db_session)
        subniche.description = "Updated description"
        result = repo.update(subniche)
        
        assert result.description == "Updated description"
    
    def test_delete(self, db_session, test_niche):
        """Testa exclusão de subniche."""
        subniche = Subniche(
            niche_id=test_niche.id,
            name="Blockchain",
            description="Blockchain subniche"
        )
        db_session.add(subniche)
        db_session.commit()
        db_session.refresh(subniche)
        
        repo = SubnicheRepository(db_session)
        subniche_id = subniche.id
        repo.delete(subniche)
        
        result = repo.get_by_id(subniche_id)
        assert result is None


class TestNicheScoreRepository:
    """Testes para NicheScoreRepository."""
    
    def test_get_latest_by_niche_id(self, db_session, test_niche):
        """Testa obtenção do score mais recente de um niche."""
        score = NicheScore(
            niche_id=test_niche.id,
            score=85.5,
            competition_score=30.0,
            growth_score=90.0,
            monetization_score=80.0,
            outlier_rate=25.0,
            avg_vph=1500.0,
            calculated_at=datetime.now(timezone.utc)
        )
        db_session.add(score)
        db_session.commit()
        
        repo = NicheScoreRepository(db_session)
        result = repo.get_latest_by_niche_id(test_niche.id)
        
        assert result is not None
        assert result.score == 85.5
    
    def test_get_all_latest(self, db_session, test_niche):
        """Testa obtenção de todos os scores mais recentes."""
        score = NicheScore(
            niche_id=test_niche.id,
            score=85.5,
            competition_score=30.0,
            growth_score=90.0,
            monetization_score=80.0,
            outlier_rate=25.0,
            avg_vph=1500.0,
            calculated_at=datetime.now(timezone.utc)
        )
        db_session.add(score)
        db_session.commit()
        
        repo = NicheScoreRepository(db_session)
        result = repo.get_all_latest()
        
        assert isinstance(result, list)
    
    def test_create(self, db_session, test_niche):
        """Testa criação de score."""
        repo = NicheScoreRepository(db_session)
        score = NicheScore(
            niche_id=test_niche.id,
            score=90.0,
            competition_score=25.0,
            growth_score=95.0,
            monetization_score=85.0,
            outlier_rate=30.0,
            avg_vph=2000.0,
            calculated_at=datetime.now(timezone.utc)
        )
        result = repo.create(score)
        
        assert result.id is not None
        assert result.score == 90.0


class TestSubnicheScoreRepository:
    """Testes para SubnicheScoreRepository."""
    
    def test_get_latest_by_subniche_id(self, db_session, test_niche):
        """Testa obtenção do score mais recente de um subniche."""
        subniche = Subniche(
            niche_id=test_niche.id,
            name="Python",
            description="Python subniche"
        )
        db_session.add(subniche)
        db_session.commit()
        db_session.refresh(subniche)
        
        score = SubnicheScore(
            subniche_id=subniche.id,
            score=88.0,
            competition_score=30.0,
            growth_score=90.0,
            monetization_score=80.0,
            outlier_rate=25.0,
            avg_vph=1500.0,
            calculated_at=datetime.now(timezone.utc)
        )
        db_session.add(score)
        db_session.commit()
        
        repo = SubnicheScoreRepository(db_session)
        result = repo.get_latest_by_subniche_id(subniche.id)
        
        assert result is not None
        assert result.score == 88.0
    
    def test_get_latest_by_niche_id(self, db_session, test_niche):
        """Testa obtenção de scores por niche_id."""
        subniche = Subniche(
            niche_id=test_niche.id,
            name="JavaScript",
            description="JS subniche"
        )
        db_session.add(subniche)
        db_session.commit()
        db_session.refresh(subniche)
        
        score = SubnicheScore(
            subniche_id=subniche.id,
            score=87.0,
            competition_score=30.0,
            growth_score=90.0,
            monetization_score=80.0,
            outlier_rate=25.0,
            avg_vph=1500.0,
            calculated_at=datetime.now(timezone.utc)
        )
        db_session.add(score)
        db_session.commit()
        
        repo = SubnicheScoreRepository(db_session)
        result = repo.get_latest_by_niche_id(test_niche.id)
        
        assert isinstance(result, list)
    
    def test_create(self, db_session, test_niche):
        """Testa criação de score de subniche."""
        subniche = Subniche(
            niche_id=test_niche.id,
            name="Go",
            description="Go subniche"
        )
        db_session.add(subniche)
        db_session.commit()
        db_session.refresh(subniche)
        
        repo = SubnicheScoreRepository(db_session)
        score = SubnicheScore(
            subniche_id=subniche.id,
            score=86.0,
            competition_score=30.0,
            growth_score=90.0,
            monetization_score=80.0,
            outlier_rate=25.0,
            avg_vph=1500.0,
            calculated_at=datetime.now(timezone.utc)
        )
        result = repo.create(score)
        
        assert result.id is not None
        assert result.score == 86.0


class TestVideoFormatRepository:
    """Testes para VideoFormatRepository."""
    
    def test_get_by_id(self, db_session, test_niche):
        """Testa obtenção de formato por ID."""
        subniche = Subniche(
            niche_id=test_niche.id,
            name="Tutorials",
            description="Tutorial subniche"
        )
        db_session.add(subniche)
        db_session.commit()
        db_session.refresh(subniche)
        
        video_format = VideoFormat(
            subniche_id=subniche.id,
            niche_id=test_niche.id,
            name="Tutorial"
        )
        db_session.add(video_format)
        db_session.commit()
        db_session.refresh(video_format)
        
        repo = VideoFormatRepository(db_session)
        result = repo.get_by_id(video_format.id)
        
        assert result is not None
        assert result.name == "Tutorial"
    
    def test_get_by_subniche_id(self, db_session, test_niche):
        """Testa obtenção de formatos por subniche_id."""
        subniche = Subniche(
            niche_id=test_niche.id,
            name="Reviews",
            description="Review subniche"
        )
        db_session.add(subniche)
        db_session.commit()
        db_session.refresh(subniche)
        
        video_format = VideoFormat(
            subniche_id=subniche.id,
            niche_id=test_niche.id,
            name="Product Review"
        )
        db_session.add(video_format)
        db_session.commit()
        
        repo = VideoFormatRepository(db_session)
        result = repo.get_by_subniche_id(subniche.id)
        
        assert isinstance(result, list)
        assert len(result) >= 1
    
    def test_create(self, db_session, test_niche):
        """Testa criação de formato."""
        subniche = Subniche(
            niche_id=test_niche.id,
            name="Vlogs",
            description="Vlog subniche"
        )
        db_session.add(subniche)
        db_session.commit()
        db_session.refresh(subniche)
        
        repo = VideoFormatRepository(db_session)
        video_format = VideoFormat(
            subniche_id=subniche.id,
            niche_id=test_niche.id,
            name="Daily Vlog"
        )
        result = repo.create(video_format)
        
        assert result.id is not None
        assert result.name == "Daily Vlog"


class TestContentPlanRepository:
    """Testes para ContentPlanRepository."""
    
    def test_get_by_id(self, db_session, test_user, test_niche):
        """Testa obtenção de plano por ID."""
        plan = ContentPlan(
            id=str(uuid.uuid4()),
            user_id=test_user.id,
            niche_id=test_niche.id,
            period_days=30
        )
        db_session.add(plan)
        db_session.commit()
        
        repo = ContentPlanRepository(db_session)
        result = repo.get_by_id(plan.id)
        
        assert result is not None
        assert result.period_days == 30
    
    def test_get_by_user_id(self, db_session, test_user, test_niche):
        """Testa obtenção de planos por user_id."""
        plan = ContentPlan(
            id=str(uuid.uuid4()),
            user_id=test_user.id,
            niche_id=test_niche.id,
            period_days=7
        )
        db_session.add(plan)
        db_session.commit()
        
        repo = ContentPlanRepository(db_session)
        result = repo.get_by_user_id(str(test_user.id))
        
        assert isinstance(result, list)
        assert len(result) >= 1
    
    def test_create(self, db_session, test_user, test_niche):
        """Testa criação de plano."""
        repo = ContentPlanRepository(db_session)
        plan = ContentPlan(
            id=str(uuid.uuid4()),
            user_id=test_user.id,
            niche_id=test_niche.id,
            period_days=7
        )
        result = repo.create(plan)
        
        assert result.id is not None
        assert result.period_days == 7
    
    def test_update(self, db_session, test_user, test_niche):
        """Testa atualização de plano."""
        plan = ContentPlan(
            id=str(uuid.uuid4()),
            user_id=test_user.id,
            niche_id=test_niche.id,
            period_days=7
        )
        db_session.add(plan)
        db_session.commit()
        db_session.refresh(plan)
        
        repo = ContentPlanRepository(db_session)
        plan.period_days = 30
        result = repo.update(plan)
        
        assert result.period_days == 30
    
    def test_delete(self, db_session, test_user, test_niche):
        """Testa exclusão de plano."""
        plan = ContentPlan(
            id=str(uuid.uuid4()),
            user_id=test_user.id,
            niche_id=test_niche.id,
            period_days=7
        )
        db_session.add(plan)
        db_session.commit()
        db_session.refresh(plan)
        
        repo = ContentPlanRepository(db_session)
        plan_id = plan.id
        repo.delete(plan)
        
        result = repo.get_by_id(plan_id)
        assert result is None


class TestUserProgressRepository:
    """Testes para UserProgressRepository."""
    
    def test_get_by_user_and_plan(self, db_session, test_user, test_niche):
        """Testa obtenção de progresso por usuário e plano."""
        plan = ContentPlan(
            id=str(uuid.uuid4()),
            user_id=test_user.id,
            niche_id=test_niche.id,
            period_days=7
        )
        db_session.add(plan)
        db_session.commit()
        
        progress = UserProgress(
            user_id=test_user.id,
            plan_id=plan.id,
            step="day1",
            status="completed"
        )
        db_session.add(progress)
        db_session.commit()
        
        repo = UserProgressRepository(db_session)
        result = repo.get_by_user_and_plan(str(test_user.id), plan.id)
        
        assert isinstance(result, list)
        assert len(result) >= 1
    
    def test_get_by_user_plan_step(self, db_session, test_user, test_niche):
        """Testa obtenção de progresso por step específico."""
        plan = ContentPlan(
            id=str(uuid.uuid4()),
            user_id=test_user.id,
            niche_id=test_niche.id,
            period_days=7
        )
        db_session.add(plan)
        db_session.commit()
        
        progress = UserProgress(
            user_id=test_user.id,
            plan_id=plan.id,
            step="day2",
            status="pending"
        )
        db_session.add(progress)
        db_session.commit()
        
        repo = UserProgressRepository(db_session)
        result = repo.get_by_user_plan_step(str(test_user.id), plan.id, "day2")
        
        assert result is not None
        assert result.step == "day2"
    
    def test_create_or_update(self, db_session, test_user, test_niche):
        """Testa criação ou atualização de progresso."""
        plan = ContentPlan(
            id=str(uuid.uuid4()),
            user_id=test_user.id,
            niche_id=test_niche.id,
            period_days=7
        )
        db_session.add(plan)
        db_session.commit()
        
        repo = UserProgressRepository(db_session)
        progress = UserProgress(
            user_id=test_user.id,
            plan_id=plan.id,
            step="day3",
            status="completed"
        )
        result = repo.create_or_update(progress)
        
        assert result.id is not None
        assert result.status == "completed"
    
    def test_get_completion_rate(self, db_session, test_user, test_niche):
        """Testa cálculo de taxa de conclusão."""
        plan = ContentPlan(
            id=str(uuid.uuid4()),
            user_id=test_user.id,
            niche_id=test_niche.id,
            period_days=7
        )
        db_session.add(plan)
        db_session.commit()
        
        # Criar alguns progressos
        for i in range(1, 6):
            progress = UserProgress(
                user_id=test_user.id,
                plan_id=plan.id,
                step=f"day{i}",
                status="completed" if i <= 3 else "pending"
            )
            db_session.add(progress)
        db_session.commit()
        
        repo = UserProgressRepository(db_session)
        # get_completion_rate espera strings para user_id e plan_id
        # Retorna porcentagem (0-100), não decimal
        rate = repo.get_completion_rate(str(test_user.id), str(plan.id))
        
        # 3 de 5 completados = 60%
        assert rate == 60.0
