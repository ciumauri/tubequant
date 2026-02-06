"""Testes dos endpoints do dashboard: summary e outliers."""
from uuid import uuid4

import pytest
from fastapi import status

from app.core.auth import get_password_hash
from app.models.channel import Channel, UserChannel
from app.models.user import User, UserRole
from app.models.video import Video


@pytest.fixture
def user_with_channel(db_session):
    """Usuário com um canal e um vídeo (para testes de dashboard)."""
    user = User(
        email=f"dashboard_{uuid4().hex[:8]}@example.com",
        password_hash=get_password_hash("senha123"),
        role=UserRole.USER,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    channel = Channel(
        id="UCdashboard12345678901234",
        title="Canal Teste",
        sub_count=5000,
        view_count=100000,
        video_count=20,
    )
    db_session.add(channel)
    db_session.commit()
    db_session.refresh(channel)

    uc = UserChannel(user_id=user.id, channel_id=channel.id)
    db_session.add(uc)
    db_session.commit()

    video = Video(
        id="videoid12345678901234567",
        channel_id=channel.id,
        title="Vídeo Teste",
        total_views=10000,
        last_vph=500.5,
        is_outlier=False,
    )
    db_session.add(video)
    db_session.commit()
    db_session.refresh(video)

    return user, channel, video


@pytest.fixture
def auth_headers_dashboard(client, user_with_channel):
    """Login do usuário que tem canal e retorna headers."""
    user, _, _ = user_with_channel
    response = client.post(
        "/api/auth/login",
        json={"email": user.email, "password": "senha123"},
    )
    assert response.status_code == 200
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_dashboard_summary_sem_auth(client):
    """GET /api/dashboard/summary sem token retorna 401."""
    response = client.get("/api/dashboard/summary")
    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_dashboard_summary_com_auth_sem_canais(client, auth_headers):
    """GET /api/dashboard/summary com usuário sem canais retorna zeros."""
    response = client.get("/api/dashboard/summary", headers=auth_headers)
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["total_videos"] == 0
    assert data["total_outliers"] == 0
    assert data["total_channels"] == 0
    assert data["avg_vph"] is None


def test_dashboard_summary_com_canal_e_video(client, user_with_channel, auth_headers_dashboard):
    """GET /api/dashboard/summary com canal e vídeo retorna totais corretos."""
    user, channel, video = user_with_channel
    response = client.get("/api/dashboard/summary", headers=auth_headers_dashboard)
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["total_videos"] == 1
    assert data["total_outliers"] == 0
    assert data["total_channels"] == 1
    assert data["avg_vph"] == 500.5


def test_dashboard_summary_com_outlier(client, user_with_channel, auth_headers_dashboard, db_session):
    """GET /api/dashboard/summary conta outliers."""
    user, channel, video = user_with_channel
    video.is_outlier = True
    db_session.commit()

    response = client.get("/api/dashboard/summary", headers=auth_headers_dashboard)
    assert response.status_code == status.HTTP_200_OK
    assert response.json()["total_outliers"] == 1


def test_dashboard_outliers_sem_auth(client):
    """GET /api/dashboard/outliers sem token retorna 401."""
    response = client.get("/api/dashboard/outliers")
    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_dashboard_outliers_com_auth_lista_vazia(client, auth_headers):
    """GET /api/dashboard/outliers com usuário sem canais retorna lista vazia."""
    response = client.get("/api/dashboard/outliers", headers=auth_headers)
    assert response.status_code == status.HTTP_200_OK
    assert response.json() == []


def test_dashboard_refresh_sem_auth(client):
    """POST /api/dashboard/refresh sem token retorna 401."""
    response = client.post("/api/dashboard/refresh")
    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_dashboard_refresh_sem_canais(client, auth_headers):
    """POST /api/dashboard/refresh com usuário sem canais retorna 400."""
    response = client.post("/api/dashboard/refresh", headers=auth_headers)
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "adicione canais" in response.json()["detail"].lower()


def test_dashboard_outliers_retorna_apenas_outliers(client, user_with_channel, auth_headers_dashboard, db_session):
    """GET /api/dashboard/outliers retorna só vídeos com is_outlier=True."""
    user, channel, video = user_with_channel
    video.is_outlier = True
    video.last_vph = 1000.0
    db_session.commit()

    response = client.get("/api/dashboard/outliers", headers=auth_headers_dashboard)
    assert response.status_code == status.HTTP_200_OK
    items = response.json()
    assert len(items) == 1
    assert items[0]["id"] == video.id
    assert items[0]["title"] == "Vídeo Teste"
    assert items[0]["channel_title"] == "Canal Teste"
    assert items[0]["last_vph"] == 1000.0
