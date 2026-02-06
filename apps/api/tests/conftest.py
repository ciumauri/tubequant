"""
Configuração de testes: DB em SQLite em memória, client com override de get_db.
Para usar Postgres, defina TEST_DATABASE_URL e use DATABASE_URL=... ao rodar pytest.
"""
import os

# Força SQLite em memória para testes (sobrescreve .env), antes de importar app.
# Para usar Postgres: TEST_DATABASE_URL=postgresql://... pytest
if "TEST_DATABASE_URL" in os.environ:
    os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
else:
    os.environ["DATABASE_URL"] = "sqlite:///:memory:"

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.main import app
from fastapi.testclient import TestClient

from app.models import User, Channel, ChannelMetricsSnapshot, UserChannel, Video, MetricsHistory  # noqa: F401 - registra modelos no Base


@pytest.fixture(scope="session")
def engine():
    url = os.environ.get("DATABASE_URL", "sqlite:///:memory:")
    opts = {
        "connect_args": {"check_same_thread": False},
        "poolclass": StaticPool,
    } if "sqlite" in url else {}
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


@pytest.fixture
def auth_headers(client, db_session):
    """Cria um usuário, faz login e retorna headers com Bearer token."""
    from app.core.auth import get_password_hash
    from app.models.user import UserRole

    user = User(
        email="teste@example.com",
        password_hash=get_password_hash("senha123"),
        role=UserRole.USER,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    response = client.post(
        "/api/auth/login",
        json={"email": "teste@example.com", "password": "senha123"},
    )
    assert response.status_code == 200
    data = response.json()
    token = data["access_token"]
    return {"Authorization": f"Bearer {token}"}
