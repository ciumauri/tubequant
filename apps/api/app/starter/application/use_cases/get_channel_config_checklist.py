"""Retorna o checklist de configuração do canal com progresso do usuário."""
from uuid import UUID

from sqlalchemy.orm import Session

from app.starter.application.channel_config_checklist_structure import get_checklist_with_task_ids
from app.starter.infrastructure.repositories import UserLaunchProgressRepository


class GetChannelConfigChecklistUseCase:
    def __init__(self, db: Session):
        self._repo = UserLaunchProgressRepository(db)

    def execute(self, user_id: str | UUID):
        uid = str(user_id)
        status_map = self._repo.get_status_map(uid)
        structure = get_checklist_with_task_ids()
        result = []
        for item in structure:
            sub_items_out = []
            for sub in item["sub_items"]:
                tid = sub["task_id"]
                sub_items_out.append({
                    "id": sub["id"],
                    "title": sub["title"],
                    "task_id": tid,
                    "status": status_map.get(tid, "pending"),
                })
            task_id = item.get("task_id")
            # Item com subitens: principal fica "completed" se todos os subitens estiverem concluídos
            if sub_items_out:
                all_sub_completed = all(s["status"] == "completed" for s in sub_items_out)
                item_status = "completed" if all_sub_completed else status_map.get(task_id, "pending")
            else:
                item_status = status_map.get(task_id, "pending") if task_id else None
            result.append({
                "item_id": item["item_id"],
                "title": item["title"],
                "task_id": task_id,
                "status": item_status,
                "sub_items": sub_items_out,
            })
        return {"items": result}
