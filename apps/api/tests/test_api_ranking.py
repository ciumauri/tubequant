"""Testes do endpoint GET /api/channels/ranking: filtros de categoria e ordenação."""
from uuid import uuid4

import pytest
from fastapi import status

from app.core.auth import get_password_hash
from app.models.channel import Channel, UserChannel
from app.models.user import User, UserRole


@pytest.fixture
def user_ranking(db_session):
    """Usuário para testes de ranking."""
    user = User(
        email=f"rank_{uuid4().hex[:8]}@example.com",
        password_hash=get_password_hash("senha123"),
        role=UserRole.USER,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def channels_ranking(db_session, user_ranking):
    """Vários canais com categorias diferentes (Tecnologia, Games, Todas)."""
    user = user_ranking
    ch_tec1 = Channel(
        id="UCrank_tec_10000000000001",
        title="Canal Tech 1",
        sub_count=10_000,
        view_count=500_000,
        video_count=50,
    )
    ch_tec2 = Channel(
        id="UCrank_tec_10000000000002",
        title="Canal Tech 2",
        sub_count=5_000,
        view_count=200_000,
        video_count=30,
    )
    ch_games = Channel(
        id="UCrank_games10000000000003",
        title="Canal Games",
        sub_count=15_000,
        view_count=800_000,
        video_count=80,
    )
    for c in (ch_tec1, ch_tec2, ch_games):
        db_session.add(c)
    db_session.commit()
    for c in (ch_tec1, ch_tec2, ch_games):
        db_session.refresh(c)

    db_session.add_all([
        UserChannel(user_id=user.id, channel_id=ch_tec1.id, category="Tecnologia"),
        UserChannel(user_id=user.id, channel_id=ch_tec2.id, category="Tecnologia"),
        UserChannel(user_id=user.id, channel_id=ch_games.id, category="Games"),
    ])
    db_session.commit()
    return [ch_tec1, ch_tec2, ch_games]


@pytest.fixture
def auth_headers_ranking(client, user_ranking):
    """Token do usuário de ranking."""
    response = client.post(
        "/api/auth/login",
        json={"email": user_ranking.email, "password": "senha123"},
    )
    assert response.status_code == 200
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_ranking_sem_auth(client):
    """GET /api/channels/ranking sem token retorna 401."""
    response = client.get("/api/channels/ranking")
    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_ranking_global_vs_categoria(client, channels_ranking, auth_headers_ranking):
    """
    Filtro de categoria deve mudar o resultado:
    - Sem category (Global/Todas): todos os canais rastreados (3).
    - category=Tecnologia: só canais com categoria Tecnologia (2).
    """
    # Global: não envia category
    r_global = client.get(
        "/api/channels/ranking",
        params={"limit": 50},
        headers=auth_headers_ranking,
    )
    assert r_global.status_code == status.HTTP_200_OK
    data_global = r_global.json()
    channels_global = data_global["channels"]
    total_global = data_global["total"]
    assert total_global == 3, "Global deve retornar 3 canais (Tech1, Tech2, Games)"
    assert len(channels_global) == 3
    categories_global = {c["category"] for c in channels_global}
    assert "Tecnologia" in categories_global and "Games" in categories_global

    # Filtro por categoria Tecnologia
    r_tec = client.get(
        "/api/channels/ranking",
        params={"category": "Tecnologia", "limit": 50},
        headers=auth_headers_ranking,
    )
    assert r_tec.status_code == status.HTTP_200_OK
    data_tec = r_tec.json()
    channels_tec = data_tec["channels"]
    total_tec = data_tec["total"]
    assert total_tec == 2, "Categoria Tecnologia deve retornar 2 canais"
    assert len(channels_tec) == 2
    for c in channels_tec:
        assert c["category"] == "Tecnologia"

    # Filtro por categoria Games
    r_games = client.get(
        "/api/channels/ranking",
        params={"category": "Games", "limit": 50},
        headers=auth_headers_ranking,
    )
    assert r_games.status_code == status.HTTP_200_OK
    data_games = r_games.json()
    assert data_games["total"] == 1
    assert len(data_games["channels"]) == 1
    assert data_games["channels"][0]["category"] == "Games"


def test_ranking_ordenacao_sort_by(client, channels_ranking, auth_headers_ranking):
    """
    sort_by deve alterar a ordem dos resultados.
    Por inscritos desc: maior primeiro (Games 15k, Tech1 10k, Tech2 5k).
    Por inscritos asc: menor primeiro (Tech2, Tech1, Games).
    """
    r_desc = client.get(
        "/api/channels/ranking",
        params={"sort_by": "subscribers", "order": "desc", "limit": 50},
        headers=auth_headers_ranking,
    )
    assert r_desc.status_code == status.HTTP_200_OK
    ch_desc = r_desc.json()["channels"]
    assert len(ch_desc) >= 3
    subs_desc = [c["sub_count"] for c in ch_desc[:3]]
    assert subs_desc == sorted(subs_desc, reverse=True), "Ordem desc: maiores primeiro"

    r_asc = client.get(
        "/api/channels/ranking",
        params={"sort_by": "subscribers", "order": "asc", "limit": 50},
        headers=auth_headers_ranking,
    )
    assert r_asc.status_code == status.HTTP_200_OK
    ch_asc = r_asc.json()["channels"]
    subs_asc = [c["sub_count"] for c in ch_asc[:3]]
    assert subs_asc == sorted(subs_asc), "Ordem asc: menores primeiro"

    # A primeira posição em desc deve ser diferente da primeira em asc (quando temos variedade)
    assert ch_desc[0]["channel_id"] != ch_asc[0]["channel_id"] or ch_desc[0]["sub_count"] == ch_asc[0]["sub_count"]


def test_ranking_sort_by_growth_retorna_200(client, channels_ranking, auth_headers_ranking):
    """sort_by=growth deve ser aceito e retornar 200 (pode ordenar por crescimento ou fallback)."""
    r = client.get(
        "/api/channels/ranking",
        params={"sort_by": "growth", "order": "desc", "limit": 10},
        headers=auth_headers_ranking,
    )
    assert r.status_code == status.HTTP_200_OK
    data = r.json()
    assert "channels" in data
    assert "total" in data
