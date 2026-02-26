"""
Testes de integração do Starter: fluxo completo com banco real (SQLite em memória).
Fase 6.2 — item 43: testar fluxo completo de geração de plano (Starter).
"""
import uuid
import pytest
from datetime import datetime, timezone

from app.models.niche import Niche, UserLaunch, UserLaunchProgress, UserLaunchState
from app.models.user import User
from app.starter.application.use_cases.generate_content_plan import GenerateContentPlanUseCase
from app.starter.application.launch_roadmap_structure import PHASE_2_COMPLETE_TASK_IDS
from app.schemas.starter import ContentPlanGenerationRequest


@pytest.fixture
def integration_niche(db_session):
    """Nicho persistido para teste de geração de plano."""
    niche = Niche(
        name="Technology",
        category="Tech",
        description="Technology niche",
    )
    db_session.add(niche)
    db_session.commit()
    db_session.refresh(niche)
    return niche


@pytest.fixture
def integration_user(db_session):
    """Usuário persistido para teste de geração de plano."""
    from app.models.user import UserRole
    from app.core.auth import get_password_hash

    user = User(
        id=uuid.uuid4(),
        email="integration@example.com",
        password_hash=get_password_hash("pass"),
        role=UserRole.USER,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def phase_2_complete(db_session, integration_user):
    """Marca todas as tarefas dos dias 1–7 como concluídas para o usuário (exigido para gerar plano)."""
    launch = UserLaunch(user_id=integration_user.id, name="Test launch")
    db_session.add(launch)
    db_session.commit()
    db_session.refresh(launch)

    state = UserLaunchState(user_id=integration_user.id, active_launch_id=launch.id)
    db_session.add(state)
    db_session.commit()

    for task_id in PHASE_2_COMPLETE_TASK_IDS:
        progress = UserLaunchProgress(
            launch_id=launch.id,
            task_id=task_id,
            status="completed",
        )
        db_session.add(progress)
    db_session.commit()
    return integration_user


class TestGenerateContentPlanIntegration:
    """Fluxo completo: use case + StarterService + repositórios contra DB real."""

    def test_generate_content_plan_creates_plan(
        self, db_session, integration_niche, integration_user, phase_2_complete
    ):
        """Gera plano de conteúdo com nicho existente; retorna plano com dias e métricas."""
        use_case = GenerateContentPlanUseCase(db_session)
        request = ContentPlanGenerationRequest(
            niche_id=integration_niche.name,
            period_days=21,
            goal="income",
            time_available_hours=10,
            format="shorts",
            effort="30min",
            mode="viral",
        )
        response = use_case.execute(request, integration_user.id)

        assert response.plan is not None
        assert response.plan.niche_id == integration_niche.id
        assert response.plan.period_days == 21
        assert response.plan.user_id == str(integration_user.id)
        assert response.estimated_videos >= 1
        assert response.difficulty_level in ("easy", "medium", "hard", "expert")
        assert 0 <= response.success_probability <= 100

        import json
        plan_data = json.loads(response.plan.plan_json)
        assert "daily_tasks" in plan_data or "days" in str(plan_data)
        assert integration_niche.name in str(plan_data) or "Technology" in str(plan_data)

    def test_generate_content_plan_invalid_niche_raises(self, db_session, integration_user, phase_2_complete):
        """Nicho inexistente deve levantar ValueError."""
        use_case = GenerateContentPlanUseCase(db_session)
        request = ContentPlanGenerationRequest(
            niche_id="NichoQueNaoExiste",
            period_days=21,
        )
        with pytest.raises(ValueError) as exc_info:
            use_case.execute(request, integration_user.id)
        assert "not found" in str(exc_info.value).lower() or "NichoQueNaoExiste" in str(exc_info.value)
