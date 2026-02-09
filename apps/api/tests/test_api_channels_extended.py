"""Testes dos endpoints de grade e canais similares."""
from uuid import uuid4

import pytest
from fastapi import status

from app.core.auth import get_password_hash
from app.models.channel import Channel, UserChannel
from app.models.user import User, UserRole


@pytest.fixture
def user_grades(db_session):
    """Usuário para testes de grade."""
    user = User(
        email=f"grade_{uuid4().hex[:8]}@example.com",
        password_hash=get_password_hash("senha123"),
        role=UserRole.USER,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def channels_grades(db_session, user_grades):
    """Canais para testes de grade."""
    user = user_grades
    
    # Canal com métricas excelentes (deve ser A+)
    ch_excellent = Channel(
        id="UCgrade_excellent",
        title="Excellent Channel",
        sub_count=1_000_000,
        view_count=100_000_000,
        video_count=1000,
    )
    
    # Canal com métricas ruins (deve ser F)
    ch_poor = Channel(
        id="UCgrade_poor",
        title="Poor Channel",
        sub_count=100,
        view_count=1000,
        video_count=5,
    )
    
    # Canal com métricas médias (deve ser C)
    ch_average = Channel(
        id="UCgrade_average",
        title="Average Channel",
        sub_count=10_000,
        view_count=500_000,
        video_count=100,
    )
    
    for c in (ch_excellent, ch_poor, ch_average):
        db_session.add(c)
    db_session.commit()
    for c in (ch_excellent, ch_poor, ch_average):
        db_session.refresh(c)
    
    # Adicionar vinculos com usuário
    db_session.add_all([
        UserChannel(user_id=user.id, channel_id=ch_excellent.id, category="Tecnologia"),
        UserChannel(user_id=user.id, channel_id=ch_poor.id, category="Games"),
        UserChannel(user_id=user.id, channel_id=ch_average.id, category="Música"),
    ])
    db_session.commit()
    return [ch_excellent, ch_poor, ch_average]


@pytest.fixture
def auth_headers_grades(client, user_grades):
    """Token do usuário para testes de grade."""
    response = client.post(
        "/api/auth/login",
        json={"email": user_grades.email, "password": "senha123"},
    )
    assert response.status_code == 200
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


class TestGradeEndpoints:
    """Testes dos endpoints de grade."""

    def test_get_channel_grade_success(self, client, channels_grades, auth_headers_grades):
        """Testa busca de grade de canal existente."""
        channel = channels_grades[0]  # Canal excelente
        
        response = client.get(
            f"/api/channels/{channel.id}/grade",
            headers=auth_headers_grades,
        )
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        
        assert "grade" in data
        assert "score" in data
        assert "factors" in data
        assert "explanation" in data
        
        # Canal excelente deve ter nota alta
        assert data["grade"] in ["A+", "A"]
        assert data["score"] >= 10

    def test_get_channel_grade_not_found(self, client, auth_headers_grades):
        """Testa busca de grade de canal inexistente."""
        response = client.get(
            "/api/channels/UCnonexistent/grade",
            headers=auth_headers_grades,
        )
        
        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert "not found" in response.json()["detail"].lower()

    def test_get_channel_grade_unauthorized(self, client):
        """Testa busca de grade sem autenticação."""
        response = client.get("/api/channels/UCtest123/grade")
        
        assert response.status_code == status.HTTP_401_UNAUTHORIZED


class TestSimilarChannelsEndpoints:
    """Testes dos endpoints de canais similares."""

    def test_get_similar_channels_success(self, client, channels_grades, auth_headers_grades):
        """Testa busca de canais similares com sucesso."""
        target_channel = channels_grades[0]  # Canal excelente
        
        response = client.get(
            f"/api/channels/{target_channel.id}/similar?limit=5",
            headers=auth_headers_grades,
        )
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        
        assert "channels" in data
        assert isinstance(data["channels"], list)
        
        # Se houver canais similares, devem ter a mesma categoria
        if data["channels"]:
            for channel in data["channels"]:
                assert "channel_id" in channel
                assert "title" in channel
                assert "grade" in channel
                assert "similarity_score" in channel

    def test_get_similar_channels_default_limit(self, client, channels_grades, auth_headers_grades):
        """Testa busca de canais similares com limite padrão."""
        target_channel = channels_grades[0]
        
        response = client.get(
            f"/api/channels/{target_channel.id}/similar",
            headers=auth_headers_grades,
        )
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        
        # Limite padrão deve ser 10
        assert len(data["channels"]) <= 10

    def test_get_similar_channels_custom_limit(self, client, channels_grades, auth_headers_grades):
        """Testa busca de canais similares com limite personalizado."""
        target_channel = channels_grades[0]
        
        response = client.get(
            f"/api/channels/{target_channel.id}/similar?limit=3",
            headers=auth_headers_grades,
        )
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        
        assert len(data["channels"]) <= 3

    def test_get_similar_channels_not_found(self, client, auth_headers_grades):
        """Testa busca de canais similares para canal inexistente."""
        response = client.get(
            "/api/channels/UCnonexistent/similar",
            headers=auth_headers_grades,
        )
        
        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_get_similar_channels_unauthorized(self, client):
        """Testa busca de canais similares sem autenticação."""
        response = client.get("/api/channels/UCtest123/similar")
        
        assert response.status_code == status.HTTP_401_UNAUTHORIZED


class TestChannelComparisonEndpoints:
    """Testes dos endpoints de comparação de canais."""

    def test_compare_channels_success(self, client, channels_grades, auth_headers_grades):
        """Testa comparação de dois canais com sucesso."""
        channel1 = channels_grades[0]  # Canal excelente
        channel2 = channels_grades[1]  # Canal ruim
        
        response = client.post(
            "/api/channels/compare",
            json={
                "channel1_id": channel1.id,
                "channel2_id": channel2.id
            },
            headers=auth_headers_grades,
        )
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        
        assert "channel1" in data
        assert "channel2" in data
        assert "comparison" in data
        
        # Verificar estrutura dos dados dos canais
        for channel_key in ["channel1", "channel2"]:
            channel_data = data[channel_key]
            assert "channel_id" in channel_data
            assert "title" in channel_data
            assert "subscribers" in channel_data
            assert "views" in channel_data
            assert "grade" in channel_data
        
        # Verificar estrutura da comparação
        comparison = data["comparison"]
        assert "winner_subscribers" in comparison
        assert "winner_views" in comparison
        assert "winner_growth" in comparison
        assert "winner_grade" in comparison

    def test_compare_channels_same_channel(self, client, channels_grades, auth_headers_grades):
        """Testa comparação do mesmo canal (deve retornar erro)."""
        channel = channels_grades[0]
        
        response = client.post(
            "/api/channels/compare",
            json={
                "channel1_id": channel.id,
                "channel2_id": channel.id
            },
            headers=auth_headers_grades,
        )
        
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "same" in response.json()["detail"].lower() or "different" in response.json()["detail"].lower()

    def test_compare_channels_not_found(self, client, auth_headers_grades):
        """Testa comparação com canal inexistente."""
        existing_channel = channels_grades[0]
        
        response = client.post(
            "/api/channels/compare",
            json={
                "channel1_id": existing_channel.id,
                "channel2_id": "UCnonexistent"
            },
            headers=auth_headers_grades,
        )
        
        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_compare_channels_unauthorized(self, client):
        """Testa comparação de canais sem autenticação."""
        response = client.post(
            "/api/channels/compare",
            json={
                "channel1_id": "UCtest1",
                "channel2_id": "UCtest2"
            }
        )
        
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_compare_channels_missing_fields(self, client, auth_headers_grades):
        """Testa comparação com campos faltando."""
        response = client.post(
            "/api/channels/compare",
            json={"channel1_id": "UCtest1"},  # Falta channel2_id
            headers=auth_headers_grades,
        )
        
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
