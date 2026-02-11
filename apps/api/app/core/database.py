from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy.pool import StaticPool

from app.core.config import settings

_connect_args = {}
_poolclass = None
_db_url = settings.database_url
if "sqlite" in _db_url.lower():
    _connect_args = {"check_same_thread": False}
    _poolclass = StaticPool

engine = create_engine(
    _db_url,
    connect_args=_connect_args,
    poolclass=_poolclass,
    pool_pre_ping=_poolclass is None,
    echo=settings.debug,
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
