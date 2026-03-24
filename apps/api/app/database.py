# Shim de compatibilidade — o módulo central está em app.core.database
from app.core.database import Base, SessionLocal, engine, get_db  # noqa: F401
