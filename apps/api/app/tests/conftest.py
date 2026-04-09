"""
Conftest para testes em app/tests: fornece db_session e engine.
Garante que testes em app/tests/ vejam as mesmas fixtures que tests/.
"""
import os

if "TEST_DATABASE_URL" in os.environ:
    os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
else:
    os.environ["DATABASE_URL"] = os.environ.get("DATABASE_URL", "sqlite:///:memory:")

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.main import app
from app.models import User, Channel, ChannelMetricsSnapshot, UserChannel, Video, MetricsHistory  # noqa: F401
from app.models.niche import Niche, Subniche, NicheScore, SubnicheScore, VideoFormat, ContentPlan, UserProgress  # noqa: F401
from app.models.cpm_config import CPMConfig, CountryInfo  # noqa: F401
from fastapi.testclient import TestClient


@pytest.fixture(scope="session")
def engine():
    url = os.environ.get("DATABASE_URL", "sqlite:///:memory:")
    opts = (
        {"connect_args": {"check_same_thread": False}, "poolclass": StaticPool}
        if "sqlite" in url
        else {}
    )
    _engine = create_engine(url, **opts)
    Base.metadata.create_all(_engine)
    return _engine


@pytest.fixture
def db_session(engine):
    connection = engine.connect()
    transaction = connection.begin()
    Session = sessionmaker(bind=connection, expire_on_commit=False)
    session = Session()
    yield session
    session.close()
    if transaction.is_active:
        transaction.rollback()
    connection.close()


@pytest.fixture
def client(db_session):
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
