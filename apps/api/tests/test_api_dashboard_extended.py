"""Testes dos novos endpoints do dashboard (timeline, channel-comparison)."""
from datetime import datetime, timedelta
from unittest.mock import patch
from uuid import uuid4

import pytest
from fastapi import status

from app.core.auth import get_password_hash
from app.models.channel import Channel, UserChannel, ChannelMetricsSnapshot
from app.models.user import User, UserRole
from app.models.video import Video


@pytest.fixture
def user_dashboard_extended(db_session):
    """Usuário para testes do dashboard estendido."""
    user = User(
        email=f"dash_ext_{uuid4().hex[:8]}@example.com",
        password_hash=get_password_hash("senha123"),
        role=UserRole.USER,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def channels_dashboard_extended(db_session, user_dashboard_extended):
    """Canais e snapshots para testes do dashboard."""
    user = user_dashboard_extended
    
    # Criar canais
    ch1 = Channel(
        id="UCdash_ext_1",
        title="Channel 1",
        sub_count=10000,
        view_count=1000000,
        video_count=100,
    )
    ch2 = Channel(
        id="UCdash_ext_2",
        title="Channel 2",
        sub_count=20000,
        view_count=2000000,
        video_count=200,
    )
    ch3 = Channel(
        id="UCdash_ext_3",
        title="Channel 3",
        sub_count=5000,
        view_count=500000,
        video_count=50,
    )
    
    for c in (ch1, ch2, ch3):
        db_session.add(c)
    db_session.commit()
    for c in (ch1, ch2, ch3):
        db_session.refresh(c)
    
    # Criar snapshots para timeline (crescimento simulado ao longo dos dias)
    base_date = (datetime.utcnow() - timedelta(days=30)).date()
    for channel in (ch1, ch2, ch3):
        base_v = (channel.view_count or 0) - 30 * 5000
        base_s = (channel.sub_count or 0) - 30 * 50
        for day in range(30):
            d = base_date + timedelta(days=day)
            snapshot = ChannelMetricsSnapshot(
                channel_id=channel.id,
                snapshot_date=d,
                view_count=max(0, base_v + day * 5000),
                sub_count=max(0, base_s + day * 50),
            )
            db_session.add(snapshot)
    
    # Adicionar vinculos com usuário e categorias
    db_session.add_all([
        UserChannel(user_id=user.id, channel_id=ch1.id, category="Tecnologia"),
        UserChannel(user_id=user.id, channel_id=ch2.id, category="Games"),
        UserChannel(user_id=user.id, channel_id=ch3.id, category="Música"),
    ])
    db_session.commit()
    return [ch1, ch2, ch3]


@pytest.fixture
def auth_headers_dashboard_extended(client, user_dashboard_extended):
    """Token do usuário para testes do dashboard estendido."""
    response = client.post(
        "/api/auth/login",
        json={"email": user_dashboard_extended.email, "password": "senha123"},
    )
    assert response.status_code == 200
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


class TestTimelineEndpoint:
    """Testes do endpoint /api/dashboard/timeline."""

    def test_get_timeline_success(self, client, channels_dashboard_extended, auth_headers_dashboard_extended):
        """Testa busca de timeline com sucesso."""
        response = client.get(
            "/api/dashboard/timeline?days=30",
            headers=auth_headers_dashboard_extended,
        )
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        
        assert "data" in data
        assert isinstance(data["data"], list)
        
        # Deve ter dados para vários dias
        assert len(data["data"]) > 0
        
        # Verificar estrutura dos dados de timeline
        for item in data["data"]:
            assert "date" in item
            assert "total_subscribers" in item
            assert "total_views" in item
            assert "channel_count" in item

    def test_get_timeline_default_days(self, client, channels_dashboard_extended, auth_headers_dashboard_extended):
        """Testa busca de timeline com dias padrão (30)."""
        response = client.get(
            "/api/dashboard/timeline",
            headers=auth_headers_dashboard_extended,
        )
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        
        assert "data" in data
        assert isinstance(data["data"], list)

    def test_get_timeline_custom_days(self, client, channels_dashboard_extended, auth_headers_dashboard_extended):
        """Testa busca de timeline com dias personalizados."""
        response = client.get(
            "/api/dashboard/timeline?days=7",
            headers=auth_headers_dashboard_extended,
        )
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        
        assert "data" in data
        # Com 7 dias, deve ter menos dados que com 30
        assert len(data["data"]) <= 7

    def test_get_timeline_no_channels(self, client, db_session):
        """Testa busca de timeline quando usuário não tem canais."""
        empty_user = User(
            email=f"empty_{uuid4().hex[:8]}@example.com",
            password_hash=get_password_hash("senha123"),
            role=UserRole.USER,
        )
        db_session.add(empty_user)
        db_session.commit()
        db_session.refresh(empty_user)
        
        # Login do usuário vazio
        login_response = client.post(
            "/api/auth/login",
            json={"email": empty_user.email, "password": "senha123"},
        )
        token = login_response.json()["access_token"]
        empty_headers = {"Authorization": f"Bearer {token}"}
        
        response = client.get(
            "/api/dashboard/timeline",
            headers=empty_headers,
        )
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        
        assert "data" in data
        assert "message" in data
        assert len(data["data"]) == 0

    def test_get_timeline_unauthorized(self, client):
        """Testa busca de timeline sem autenticação."""
        response = client.get("/api/dashboard/timeline")
        
        assert response.status_code == status.HTTP_401_UNAUTHORIZED


class TestChannelComparisonEndpoint:
    """Testes do endpoint /api/dashboard/channel-comparison."""

    def test_get_channel_comparison_success(self, client, channels_dashboard_extended, auth_headers_dashboard_extended):
        """Testa busca de comparação de canais com sucesso."""
        response = client.get(
            "/api/dashboard/channel-comparison",
            headers=auth_headers_dashboard_extended,
        )
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        
        assert "data" in data
        assert isinstance(data["data"], list)
        
        # Deve ter dados para os 3 canais
        assert len(data["data"]) == 3
        
        # Verificar estrutura dos dados de comparação
        for channel in data["data"]:
            assert "id" in channel
            assert "title" in channel
            assert "subscribers" in channel
            assert "views" in channel
            assert "videos" in channel
            assert "category" in channel
            assert "growth_7d" in channel
            assert "last_updated" in channel

    def test_get_channel_comparison_ordered_by_subscribers(self, client, channels_dashboard_extended, auth_headers_dashboard_extended):
        """Testa se os canais vêm ordenados por número de inscritos."""
        response = client.get(
            "/api/dashboard/channel-comparison",
            headers=auth_headers_dashboard_extended,
        )
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        
        channels = data["data"]
        
        # Verificar se está ordenado por inscritos (decrescente)
        subscribers = [ch["subscribers"] for ch in channels]
        assert subscribers == sorted(subscribers, reverse=True)

    def test_get_channel_comparison_growth_calculation(self, client, channels_dashboard_extended, auth_headers_dashboard_extended):
        """Testa cálculo de crescimento de 7 dias."""
        response = client.get(
            "/api/dashboard/channel-comparison",
            headers=auth_headers_dashboard_extended,
        )
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        
        channels = data["data"]
        
        # Verificar se o crescimento foi calculado
        for channel in channels:
            assert isinstance(channel["growth_7d"], (int, float))
            # O crescimento deve ser positivo baseado nos snapshots criados
            assert channel["growth_7d"] >= 0

    def test_get_channel_comparison_no_channels(self, client, db_session):
        """Testa comparação quando usuário não tem canais."""
        empty_user = User(
            email=f"empty_comp_{uuid4().hex[:8]}@example.com",
            password_hash=get_password_hash("senha123"),
            role=UserRole.USER,
        )
        db_session.add(empty_user)
        db_session.commit()
        db_session.refresh(empty_user)
        
        # Login do usuário vazio
        login_response = client.post(
            "/api/auth/login",
            json={"email": empty_user.email, "password": "senha123"},
        )
        token = login_response.json()["access_token"]
        empty_headers = {"Authorization": f"Bearer {token}"}
        
        response = client.get(
            "/api/dashboard/channel-comparison",
            headers=empty_headers,
        )
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        
        assert "data" in data
        assert len(data["data"]) == 0

    def test_get_channel_comparison_unauthorized(self, client):
        """Testa comparação de canais sem autenticação."""
        response = client.get("/api/dashboard/channel-comparison")
        
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_get_channel_comparison_error_handling(self, client, channels_dashboard_extended, auth_headers_dashboard_extended):
        """Testa tratamento de erros na comparação de canais."""
        # Mock para simular erro no banco
        with patch('app.repositories.channel_repository.ChannelRepository.list_by_user_id') as mock_list:
            mock_list.side_effect = Exception("Database error")
            
            response = client.get(
                "/api/dashboard/channel-comparison",
                headers=auth_headers_dashboard_extended,
            )
            
            assert response.status_code == status.HTTP_200_OK
            data = response.json()
            
            assert "data" in data
            assert "error" in data
            assert len(data["data"]) == 0
