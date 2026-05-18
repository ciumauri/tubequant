"""
Configuração de testes: DB em SQLite em memória, client com override de get_db.
Para usar Postgres, defina TEST_DATABASE_URL ou LIVE_EXPERT_SCRIPT_TEST=1 com DATABASE_URL no `.env`.
"""
import os
from pathlib import Path
from unittest.mock import Mock

_LIVE_SCRIPT = os.environ.get("LIVE_EXPERT_SCRIPT_TEST", "").strip().lower() in ("1", "true", "yes")

# Testes live (BYOK no Postgres): carregar `apps/api/.env` antes de fixar DATABASE_URL,
# para alinhar ENCRYPTION_KEY / DATABASE_URL com a API sem export manual.
if _LIVE_SCRIPT:
    try:
        from dotenv import load_dotenv

        _env_file = Path(__file__).resolve().parent.parent / ".env"
        if _env_file.is_file():
            load_dotenv(_env_file, override=False)
    except Exception:
        pass

if "TEST_DATABASE_URL" in os.environ:
    os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
elif _LIVE_SCRIPT and (os.environ.get("DATABASE_URL") or "").strip():
    pass  # Postgres (etc.) vindo do .env
else:
    os.environ["DATABASE_URL"] = "sqlite:///:memory:"

# HybridLLMService / BYOK exigem Fernet válido antes de importar a app.
if not os.environ.get("ENCRYPTION_KEY"):
    from cryptography.fernet import Fernet

    os.environ["ENCRYPTION_KEY"] = Fernet.generate_key().decode()

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.main import app
from fastapi.testclient import TestClient

from app.models.platform_setting import PlatformSetting  # noqa: F401 - platform_settings em testes
from app.models.platform_stripe_settings import PlatformStripeSettings  # noqa: F401
from app.models.platform_mercado_pago_settings import PlatformMercadoPagoSettings  # noqa: F401
from app.models.platform_payment_routing import PlatformPaymentRouting  # noqa: F401
from app.models.billing_checkout_session import BillingCheckoutSession  # noqa: F401
from app.models.platform_plan_prices import PlatformPlanPrices  # noqa: F401
from app.models import (  # noqa: F401 - registra modelos no Base
    User, Channel, ChannelMetricsSnapshot, UserChannel, Video, MetricsHistory,
    YouTubeCache, Niche, Subniche, NicheScore, SubnicheScore, VideoFormat,
    ContentPlan, UserProgress, ScraperSettings, ScraperRun, ScrapedYouTubeVideo,
    YouTubeCategory, LLMProvider, UserLLMConfig, LLMUsageLog, HybridConfig,
    CPMConfig, CountryInfo, UserAudioConfig, NarrationTask, ScrapedAsset,
)
from app.models.discovery_job_log import DiscoveryJobLog  # noqa: F401
from app.models.youtube_video_discovery_cache import YoutubeVideoDiscoveryCache  # noqa: F401
from app.models.youtube_video_discovery_excluded import YoutubeVideoDiscoveryExcluded  # noqa: F401


@pytest.fixture
def mock_env_vars():
    """Mock das variáveis de ambiente para testes."""
    original_env = {}
    
    # Salvar variáveis originais
    test_vars = [
        'YOUTUBE_API_KEY',
        'ENABLE_YTDLP',
        'ENABLE_PLAYWRIGHT',
        'ENABLE_PROXY',
        'ENABLE_TIMESCALEDB',
        'BRIGHT_DATA_CUSTOMER_ID',
        'BRIGHT_DATA_ZONE',
        'BRIGHT_DATA_PASSWORD',
        'SMARTPROXY_USERNAME',
        'SMARTPROXY_PASSWORD',
        'CUSTOM_PROXIES'
    ]
    
    for var in test_vars:
        original_env[var] = os.environ.get(var)
        if var in os.environ:
            del os.environ[var]
    
    yield original_env
    
    # Restaurar variáveis originais
    for var, value in original_env.items():
        if value is not None:
            os.environ[var] = value
        elif var in os.environ:
            del os.environ[var]


@pytest.fixture
def sample_channel_data():
    """Dados de canal de exemplo para testes."""
    return {
        "id": "test_channel_id",
        "title": "Test Channel",
        "custom_url": "testchannel",
        "sub_count": 100000,
        "view_count": 1000000,
        "video_count": 100,
        "avg_views_baseline": 10000,
        "thumbnail_url": "https://example.com/thumb.jpg"
    }


@pytest.fixture
def sample_video_data():
    """Dados de vídeo de exemplo para testes."""
    return {
        "id": "test_video_id",
        "channel_id": "test_channel_id",
        "title": "Test Video",
        "published_at": "2024-01-01T00:00:00Z",
        "thumbnail_url": "https://example.com/video_thumb.jpg",
        "total_views": 50000,
        "last_vph": 100.0,
        "is_outlier": False,
        "is_short": False
    }


@pytest.fixture
def mock_cpm_configs():
    """Configurações de CPM de exemplo."""
    return [
        {
            "niche": "financas",
            "country_code": "US",
            "cpm_min": 15.0,
            "cpm_max": 35.0,
            "cpm_avg": 25.0
        },
        {
            "niche": "tecnologia",
            "country_code": "US",
            "cpm_min": 8.0,
            "cpm_max": 20.0,
            "cpm_avg": 14.0
        }
    ]


class MockSession:
    """Mock de sessão SQLAlchemy para testes."""
    
    def __init__(self):
        self.query = Mock()
        self.add = Mock()
        self.commit = Mock()
        self.rollback = Mock()
        self.refresh = Mock()
        self.delete = Mock()
        self.execute = Mock()
        self.close = Mock()
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        pass


@pytest.fixture
def mock_db_session():
    """Mock de sessão do banco para testes."""
    return MockSession()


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
    c = TestClient(app)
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


@pytest.fixture
def auth_headers_admin(client, db_session):
    """Cria um usuário admin, faz login e retorna headers com Bearer token."""
    from app.core.auth import get_password_hash
    from app.models.user import UserRole

    user = User(
        email="admin@example.com",
        password_hash=get_password_hash("admin123"),
        role=UserRole.ADMIN,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    response = client.post(
        "/api/auth/login",
        json={"email": "admin@example.com", "password": "admin123"},
    )
    assert response.status_code == 200
    data = response.json()
    token = data["access_token"]
    return {"Authorization": f"Bearer {token}"}
