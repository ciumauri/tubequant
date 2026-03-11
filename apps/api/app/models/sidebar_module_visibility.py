"""
Configuração de visibilidade dos módulos no sidebar (admin).
Valores: hidden (oculto), test (só admin), active (todos).
"""
import uuid
from sqlalchemy import Column, String

from app.core.database import Base


class SidebarModuleVisibility(Base):
    __tablename__ = "sidebar_module_visibility"

    page_id = Column(String(64), primary_key=True)
    visibility = Column(String(16), nullable=False, default="active")  # hidden | test | active
