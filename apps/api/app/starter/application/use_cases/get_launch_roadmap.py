"""Retorna o roadmap de 21 dias com progresso do usuário, bloqueio e elegibilidade para plano."""
from uuid import UUID

from sqlalchemy.orm import Session

from app.schemas.starter import LaunchRoadmapResponse, LaunchRoadmapPhase, LaunchRoadmapTask
from app.starter.application.launch_roadmap_structure import (
    ROADMAP_STRUCTURE,
    ROADMAP_TASKS_FLAT,
    PHASE_2_COMPLETE_TASK_IDS,
)
from app.starter.infrastructure.repositories import (
    UserLaunchProgressRepository,
    UserLaunchStateRepository,
    UserLaunchRepository,
)


class GetLaunchRoadmapUseCase:
    def __init__(self, db: Session):
        self._repo = UserLaunchProgressRepository(db)
        self._state_repo = UserLaunchStateRepository(db)
        self._launch_repo = UserLaunchRepository(db)

    def execute(self, user_id: str | UUID) -> LaunchRoadmapResponse:
        uid = str(user_id)
        status_map = self._repo.get_status_map(uid)

        # Ordem plana para calcular locked (desbloqueia ao completar a anterior)
        completed_ids = {tid for tid, s in status_map.items() if s == "completed"}
        task_id_to_locked: dict[str, bool] = {}
        for i, t in enumerate(ROADMAP_TASKS_FLAT):
            tid = t["task_id"]
            prev_all_done = all(
                ROADMAP_TASKS_FLAT[j]["task_id"] in completed_ids
                for j in range(i)
            )
            task_id_to_locked[tid] = not prev_all_done

        # Ordem antiga era Validação → Escolha; quem já marcou Validação sem Escolha não fica bloqueado.
        if "day_1_niche" in completed_ids and "day_2_niche" not in completed_ids:
            task_id_to_locked["day_1_niche"] = False

        can_generate = all(
            status_map.get(tid) == "completed" for tid in PHASE_2_COMPLETE_TASK_IDS
        )

        phases: list[LaunchRoadmapPhase] = []
        for phase in ROADMAP_STRUCTURE:
            tasks = []
            for t in phase["tasks"]:
                tid = t["task_id"]
                status = status_map.get(tid, "pending")
                tasks.append(LaunchRoadmapTask(
                    task_id=tid,
                    day_number=t["day_number"],
                    title=t["title"],
                    label=t["title"],
                    description=t.get("description"),
                    status=status,
                    action_type=t.get("action_type"),
                    action_label=t.get("action_label"),
                    action_url=t.get("action_url"),
                    action_route=t.get("action_route"),
                    locked=task_id_to_locked.get(tid, True),
                ))
            phases.append(LaunchRoadmapPhase(
                phase_id=phase["phase_id"],
                title=phase["title"],
                days_range=phase["days_range"],
                tasks=tasks,
            ))

        # content_plan_id, launch_id, launch_name, target_market, script_locale, optimizer_channel_ids
        content_plan_id = None
        launch_id = None
        launch_name = None
        target_market = "BR"
        script_locale = "pt-BR"
        optimizer_channel_ids: list[str] = []
        state = self._state_repo.get_by_user_id(uid)
        if state and state.active_launch_id:
            launch_id = str(state.active_launch_id)
            launch = self._launch_repo.get_by_id(launch_id, uid)
            if launch:
                launch_name = launch.name or "Meu lançamento"
                if launch.content_plan_id:
                    content_plan_id = str(launch.content_plan_id)
                target_market = (getattr(launch, "target_market", None) or "BR").upper()
                if target_market not in ("BR", "GLOBAL"):
                    target_market = "BR"
                script_locale = getattr(launch, "script_locale", None) or "pt-BR"
                raw_opt = getattr(launch, "optimizer_channel_ids", None)
                if isinstance(raw_opt, list):
                    optimizer_channel_ids = raw_opt
        # Plano só do `user_launches.content_plan_id` do lançamento ativo — não usar
        # `user_launch_state.content_plan_id` legado (novo lançamento herdava o plano anterior).

        # suggested_global_seed_keywords: preencher apenas com fonte real (ex.: tendências BR vs Global). Nada mocado.
        suggested_global_seeds = []

        return LaunchRoadmapResponse(
            phases=phases,
            can_generate_content_plan=can_generate,
            content_plan_id=content_plan_id,
            launch_id=launch_id,
            launch_name=launch_name,
            target_market=target_market,
            script_locale=script_locale,
            suggested_global_seed_keywords=suggested_global_seeds,
            optimizer_channel_ids=optimizer_channel_ids,
        )
