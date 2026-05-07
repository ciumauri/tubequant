"""
API de visibilidade dos módulos do sidebar.
GET: qualquer usuário autenticado (para o front filtrar itens).
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.dependencies import get_current_user
from app.models.user import User
from app.models.sidebar_module_visibility import SidebarModuleVisibility

router = APIRouter(prefix="/api/sidebar-modules", tags=["sidebar-modules"])

# Todos os page_ids que podem aparecer no menu (creator + ferramentas + config + support).
# Itens de admin (admin-users, admin-scrapers, admin-modules) não entram aqui; admin sempre vê o grupo Admin.
# Rotas padronizadas em inglês.
ALL_PAGE_IDS = [
    "dashboard", "my-launches", "keyword-analyzer", "niches", "explore-niches",
    "channel-stats", "insights", "ranking",
    "title-bank", "channel-discovery", "channel-modeling", "channel-tracker", "content-generator",
    "music-studio", "earnings-estimator",
    "billing", "settings", "help",
]


@router.get("", response_model=dict[str, str])
def get_sidebar_modules(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Retorna o mapa page_id -> visibility (hidden | test | active).
    Frontend: ocultar se hidden; mostrar se active; mostrar se test e usuário for admin.
    """
    rows = db.query(SidebarModuleVisibility).all()
    by_page = {r.page_id: r.visibility for r in rows}
    return {pid: by_page.get(pid, "active") for pid in ALL_PAGE_IDS}
