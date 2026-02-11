"""Testes do endpoint de nichos."""
from uuid import uuid4

import pytest
from fastapi import status

from app.core.auth import get_password_hash
from app.models.channel import Channel, UserChannel
from app.models.user import User, UserRole


@pytest.fixture
def user_with_niche_channels(db_session):
    """Usuário com canais em categorias (nichos)."""
    user = User(
        email=f"niche_{uuid4().hex[:8]}@example.com",
        password_hash=get_password_hash("senha123"),
        role=UserRole.USER,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    for i, cat in enumerate(["Tecnologia", "Finanças", "Tecnologia"]):
        ch = Channel(
            id=f"UCniche{i}{'x' * (21 - len(str(i)))}",
            title=f"Canal {cat} {i}",
            sub_count=1000 + i * 100,
            view_count=50000,
            video_count=10,
            avg_views_baseline=3000.0 + i * 500,
        )
        db_session.add(ch)
    db_session.commit()
    for i, cat in enumerate(["Tecnologia", "Finanças", "Tecnologia"]):
        cid = f"UCniche{i}{'x' * (21 - len(str(i)))}"
        db_session.add(UserChannel(user_id=user.id, channel_id=cid, category=cat))
    db_session.commit()
    return user


@pytest.fixture
def auth_headers_niches(client, user_with_niche_channels):
    """Login do usuário com nichos."""
    response = client.post(
        "/api/auth/login",
        json={"email": user_with_niche_channels.email, "password": "senha123"},
    )
    assert response.status_code == 200
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_niches_explore_sem_auth(client):
    """GET /api/niches/explore sem token retorna 401."""
    response = client.get("/api/niches/explore")
    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_niches_explore_com_auth(client, auth_headers_niches):
    """GET /api/niches/explore retorna nichos agregados e sugeridos."""
    response = client.get("/api/niches/explore", headers=auth_headers_niches)
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert "niches" in data
    assert "total_hot" in data
    assert "total_monitored" in data
    assert "max_growth" in data
    # Deve ter nichos com dados (Tecnologia, Finanças) + sugeridos
    names = [n["name"] for n in data["niches"]]
    assert "Tecnologia" in names
    assert "Finanças" in names
    assert data["total_monitored"] >= 2
