"""Testes dos endpoints do dashboard: summary e outliers."""
from uuid import uuid4

import pytest
from fastapi import status

from app.core.auth import get_password_hash
from app.models.channel import Channel, UserChannel, ChannelMetricsSnapshot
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


# --- Stats video-types ---


def test_dashboard_stats_video_types_sem_auth(client):
    """GET /api/dashboard/stats/video-types sem token retorna 401."""
    response = client.get("/api/dashboard/stats/video-types")
    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_dashboard_stats_video_types_sem_canais(client, auth_headers):
    """GET /api/dashboard/stats/video-types sem canais retorna zeros."""
    response = client.get("/api/dashboard/stats/video-types", headers=auth_headers)
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["shorts_count"] == 0
    assert data["longs_count"] == 0
    assert data["shorts_percentage"] == 0


def test_dashboard_stats_video_types_com_shorts_e_longs(client, user_with_channel, auth_headers_dashboard, db_session):
    """GET /api/dashboard/stats/video-types conta shorts e longs."""
    user, channel, video = user_with_channel
    video.is_short = False
    short_video = Video(
        id="shortid12345678901234567",
        channel_id=channel.id,
        title="Short Teste",
        total_views=5000,
        last_vph=200.0,
        is_outlier=False,
        is_short=True,
    )
    db_session.add(short_video)
    db_session.commit()

    response = client.get("/api/dashboard/stats/video-types", headers=auth_headers_dashboard)
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["shorts_count"] == 1
    assert data["longs_count"] == 1
    assert data["shorts_percentage"] == 50.0


# --- Insights ---


def test_dashboard_insights_sem_auth(client):
    """GET /api/dashboard/insights sem token retorna 401."""
    response = client.get("/api/dashboard/insights")
    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_dashboard_insights_sem_canais(client, auth_headers):
    """GET /api/dashboard/insights sem canais retorna estrutura vazia."""
    response = client.get("/api/dashboard/insights", headers=auth_headers)
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["total_channels"] == 0
    assert data["total_videos"] == 0
    assert data["total_outliers"] == 0
    assert data["avg_vph"] == 0
    assert data["top_performing_channel"] is None
    assert data["fastest_growing_channel"] is None
    assert "content_distribution" in data
    assert "category_breakdown" in data
    assert "performance_trends" in data


def test_dashboard_insights_com_canal(client, user_with_channel, auth_headers_dashboard):
    """GET /api/dashboard/insights com canal retorna métricas."""
    response = client.get("/api/dashboard/insights", headers=auth_headers_dashboard)
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["total_channels"] == 1
    assert data["total_videos"] == 1
    assert data["total_outliers"] == 0
    assert "content_distribution" in data
    assert data["content_distribution"]["shorts"] + data["content_distribution"]["longs"] >= 0
    assert "performance_trends" in data


# --- Outliers titles ---


def test_dashboard_outliers_titles_sem_auth(client):
    """GET /api/dashboard/outliers/titles sem token retorna 401."""
    response = client.get("/api/dashboard/outliers/titles")
    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_dashboard_outliers_titles_lista_vazia(client, auth_headers):
    """GET /api/dashboard/outliers/titles sem canais retorna lista vazia."""
    response = client.get("/api/dashboard/outliers/titles", headers=auth_headers)
    assert response.status_code == status.HTTP_200_OK
    assert response.json() == []


def test_dashboard_outliers_titles_retorna_titulos(client, user_with_channel, auth_headers_dashboard, db_session):
    """GET /api/dashboard/outliers/titles retorna outliers com título longo (sem min_vph por padrão)."""
    user, channel, video = user_with_channel
    video.is_outlier = True
    video.title = "Título longo para passar no filtro de 5 caracteres"
    video.last_vph = 1500.0
    db_session.commit()

    response = client.get("/api/dashboard/outliers/titles", headers=auth_headers_dashboard)
    assert response.status_code == status.HTTP_200_OK
    items = response.json()
    assert len(items) == 1
    assert "title" in items[0]
    assert "channel_title" in items[0]
    assert items[0]["title"] == video.title


def test_dashboard_outliers_channel_id_invalido(client, user_with_channel, auth_headers_dashboard):
    """GET /api/dashboard/outliers com channel_id que não pertence ao usuário retorna lista vazia."""
    response = client.get(
        "/api/dashboard/outliers?channel_id=UCcanal_que_nao_e_meu",
        headers=auth_headers_dashboard,
    )
    assert response.status_code == status.HTTP_200_OK
    assert response.json() == []


def test_dashboard_outliers_titles_channel_id_invalido(client, user_with_channel, auth_headers_dashboard):
    """GET /api/dashboard/outliers/titles com channel_id inválido retorna lista vazia."""
    response = client.get(
        "/api/dashboard/outliers/titles?channel_id=UCcanal_invalido",
        headers=auth_headers_dashboard,
    )
    assert response.status_code == status.HTTP_200_OK
    assert response.json() == []


def test_dashboard_insights_com_snapshots_e_crescimento(client, user_with_channel, auth_headers_dashboard, db_session):
    """GET /api/dashboard/insights com canais que têm snapshots exercita fastest_growing e performance_trends."""
    from datetime import date, timedelta

    user, channel, video = user_with_channel
    today = date.today()
    past = today - timedelta(days=7)
    for d, v, s in [(past, 40_000, 900), (today, 55_000, 1100)]:
        db_session.add(ChannelMetricsSnapshot(channel_id=channel.id, snapshot_date=d, view_count=v, sub_count=s))
    db_session.commit()

    response = client.get("/api/dashboard/insights", headers=auth_headers_dashboard)
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["total_channels"] == 1
    assert "fastest_growing_channel" in data
    assert "performance_trends" in data
    assert data["performance_trends"]["improving"] + data["performance_trends"]["stable"] + data["performance_trends"]["declining"] >= 0


def test_dashboard_timeline_exception_retorna_data_vazia(client, auth_headers_dashboard):
    """Se get_timeline lançar exceção, retorna { data: [], error: ... }."""
    from unittest.mock import patch
    with patch("app.pro.application.use_cases.GetTimelineUseCase") as mock_uc:
        mock_uc.return_value.execute.side_effect = RuntimeError("DB error")
        response = client.get("/api/dashboard/timeline?days=7", headers=auth_headers_dashboard)
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["data"] == []
        assert "error" in data


def test_dashboard_channel_comparison_exception_retorna_data_vazia(client, auth_headers_dashboard):
    """Se get_channel_comparison lançar exceção, retorna { data: [], error: ... }."""
    from unittest.mock import patch
    with patch("app.pro.application.use_cases.GetChannelComparisonUseCase") as mock_uc:
        mock_uc.return_value.execute.side_effect = RuntimeError("DB error")
        response = client.get("/api/dashboard/channel-comparison", headers=auth_headers_dashboard)
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["data"] == []
        assert "error" in data


# --- Export CSV outliers ---


def test_dashboard_export_outliers_csv_sem_auth(client):
    """GET /api/dashboard/outliers/export/csv sem token retorna 401."""
    response = client.get("/api/dashboard/outliers/export/csv")
    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_dashboard_export_outliers_csv_com_auth(client, user_with_channel, auth_headers_dashboard, db_session):
    """GET /api/dashboard/outliers/export/csv retorna CSV com headers."""
    user, channel, video = user_with_channel
    video.is_outlier = True
    db_session.commit()

    response = client.get("/api/dashboard/outliers/export/csv", headers=auth_headers_dashboard)
    assert response.status_code == status.HTTP_200_OK
    assert "text/csv" in response.headers.get("Content-Type", "")
    assert "attachment" in response.headers.get("Content-Disposition", "")
    content = response.text
    assert "Video ID" in content or "Título" in content
    assert video.id in content or "videoid" in content.lower()


def test_dashboard_export_outliers_csv_channel_id_invalido(client, user_with_channel, auth_headers_dashboard):
    """GET /api/dashboard/outliers/export/csv com channel_id de outro usuário retorna CSV vazio."""
    response = client.get(
        "/api/dashboard/outliers/export/csv?channel_id=UCoutro_canal_inexistente",
        headers=auth_headers_dashboard,
    )
    assert response.status_code == status.HTTP_200_OK
    assert "text/csv" in response.headers.get("Content-Type", "")
    assert "outliers_empty" in response.headers.get("Content-Disposition", "")


# --- Export CSV outliers titles ---


def test_dashboard_export_outlier_titles_csv_sem_auth(client):
    """GET /api/dashboard/outliers/titles/export/csv sem token retorna 401."""
    response = client.get("/api/dashboard/outliers/titles/export/csv")
    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_dashboard_export_outlier_titles_csv_com_auth(client, user_with_channel, auth_headers_dashboard, db_session):
    """GET /api/dashboard/outliers/titles/export/csv retorna CSV com headers."""
    user, channel, video = user_with_channel
    video.is_outlier = True
    video.title = "Título longo para exportação de títulos"
    video.last_vph = 2000.0  # endpoint usa min_vph=1000 por padrão
    db_session.commit()

    response = client.get("/api/dashboard/outliers/titles/export/csv", headers=auth_headers_dashboard)
    assert response.status_code == status.HTTP_200_OK
    assert "text/csv" in response.headers.get("Content-Type", "")
    assert "titulos_outliers" in response.headers.get("Content-Disposition", "")
    content = response.text
    assert "Título" in content or "Video ID" in content


def test_dashboard_export_outlier_titles_csv_channel_id_invalido(client, user_with_channel, auth_headers_dashboard):
    """GET /api/dashboard/outliers/titles/export/csv com channel_id inválido retorna CSV vazio."""
    response = client.get(
        "/api/dashboard/outliers/titles/export/csv?channel_id=UCinvalido_nao_meu",
        headers=auth_headers_dashboard,
    )
    assert response.status_code == status.HTTP_200_OK
    assert "text/csv" in response.headers.get("Content-Type", "")
    assert "titulos_outliers_empty" in response.headers.get("Content-Disposition", "")


# --- Search videos live (Explorador) ---


def test_search_videos_live_com_filtros(client, auth_headers):
    """GET /api/dashboard/search-videos-live com filtros: Investimentos com pouco dinheiro, 10000 views, só longos."""
    response = client.get(
        "/api/dashboard/search-videos-live",
        params={
            "q": "Investimentos com pouco dinheiro",
            "country": "BR",
            "limit": 50,
            "min_views": 10000,
            "search_type": "videos",
        },
        headers=auth_headers,
    )
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert "videos" in data
    assert "next_token" in data
    videos = data["videos"]
    # Todos os vídeos devem ter view_count >= 10000 e não ser Shorts
    for v in videos:
        vc = v.get("view_count")
        if vc is not None:
            assert vc >= 10000, f"Vídeo {v.get('video_id')} tem {vc} views (mín 10000)"
        assert not (v.get("is_short") or False), f"Vídeo {v.get('video_id')} é Short (esperado só longos)"


def test_search_videos_live_503_when_no_hybrid_sources_enabled(client, db_session, auth_headers):
    """Nenhuma fonte ativa em Dados Híbridos: 503 com mensagem para o Explorador."""
    import json

    from app.models.hybrid_config import HybridConfig

    user = db_session.query(User).filter(User.email == "teste@example.com").first()
    assert user is not None
    cfg = {
        "youtube_api": {"enabled": False, "priority": 1},
        "ytdlp": {"enabled": False, "priority": 2},
        "playwright": {"enabled": False, "priority": 3},
    }
    db_session.add(HybridConfig(user_id=user.id, config_json=json.dumps(cfg)))
    db_session.commit()

    response = client.get(
        "/api/dashboard/search-videos-live",
        params={"q": "Kiya", "country": "BR"},
        headers=auth_headers,
    )
    assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
    detail = response.json().get("detail", "")
    assert "Nenhuma fonte ativa" in detail


def test_suggest_keywords(client, auth_headers):
    """GET /api/dashboard/suggest-keywords - Motor A: sugestões long-tail via Alphabet Soup."""
    response = client.get(
        "/api/dashboard/suggest-keywords",
        params={"q": "investimentos", "country": "BR", "max_suggestions": 10},
        headers=auth_headers,
    )
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert "keywords" in data
    keywords = data["keywords"]
    assert isinstance(keywords, list)
    for k in keywords:
        assert "keyword" in k
        assert "volume_score" in k
        assert "trend" in k


def test_suggest_keywords_empty_query(client, auth_headers):
    """GET /api/dashboard/suggest-keywords com q vazio retorna keywords vazia."""
    response = client.get(
        "/api/dashboard/suggest-keywords",
        params={"q": ""},
        headers=auth_headers,
    )
    assert response.status_code == status.HTTP_200_OK
    assert response.json()["keywords"] == []
