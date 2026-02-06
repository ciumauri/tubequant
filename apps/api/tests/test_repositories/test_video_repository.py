"""Testes do VideoRepository: create_or_update, add_metrics_record, get_recent_metrics."""
from datetime import datetime, timezone
from uuid import uuid4

import pytest

from app.models.channel import Channel, UserChannel
from app.models.user import User, UserRole
from app.models.video import Video, MetricsHistory
from app.repositories.video_repository import VideoRepository


@pytest.fixture
def test_channel(db_session):
    """Cria um canal de teste (global + vínculo)."""
    user = User(
        email=f"user_{uuid4().hex[:8]}@example.com",
        password_hash="hash",
        role=UserRole.USER,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    channel = Channel(
        id="UCvideo12345678901234567",
        title="Test Channel",
        sub_count=1000,
        view_count=50000,
        video_count=10,
    )
    db_session.add(channel)
    db_session.commit()
    db_session.refresh(channel)

    db_session.add(UserChannel(user_id=user.id, channel_id=channel.id))
    db_session.commit()
    return channel


def test_create_or_update_create(db_session, test_channel):
    """create_or_update cria vídeo quando não existe."""
    repo = VideoRepository(db_session)
    video = repo.create_or_update(
        "vid001",
        test_channel.id,
        title="Novo Vídeo",
        published_at=datetime.now(timezone.utc),
        thumbnail_url="https://example.com/thumb.jpg",
        total_views=1000,
    )
    assert video.id == "vid001"
    assert video.channel_id == test_channel.id
    assert video.title == "Novo Vídeo"
    assert video.total_views == 1000
    assert video.thumbnail_url == "https://example.com/thumb.jpg"


def test_create_or_update_update(db_session, test_channel):
    """create_or_update atualiza vídeo quando já existe."""
    repo = VideoRepository(db_session)
    repo.create_or_update(
        "vid002",
        test_channel.id,
        title="Original",
        total_views=500,
    )
    video = repo.create_or_update(
        "vid002",
        test_channel.id,
        title="Atualizado",
        total_views=1500,
    )
    assert video.title == "Atualizado"
    assert video.total_views == 1500
    # Apenas um registro na tabela
    all_videos = db_session.query(Video).filter_by(id="vid002").all()
    assert len(all_videos) == 1


def test_add_metrics_record(db_session, test_channel):
    """add_metrics_record insere registro em metrics_history."""
    repo = VideoRepository(db_session)
    repo.create_or_update("vid003", test_channel.id, total_views=2000)
    record = repo.add_metrics_record("vid003", 2000)
    assert record.video_id == "vid003"
    assert record.view_count == 2000
    assert record.collected_at is not None


def test_get_recent_metrics_empty(db_session, test_channel):
    """get_recent_metrics retorna lista vazia quando não há métricas."""
    repo = VideoRepository(db_session)
    repo.create_or_update("vid004", test_channel.id, total_views=100)
    metrics = repo.get_recent_metrics("vid004", limit=2)
    assert metrics == []


def test_get_recent_metrics_one_record(db_session, test_channel):
    """get_recent_metrics retorna um registro quando há apenas um."""
    repo = VideoRepository(db_session)
    repo.create_or_update("vid005", test_channel.id, total_views=100)
    repo.add_metrics_record("vid005", 100)
    metrics = repo.get_recent_metrics("vid005", limit=2)
    assert len(metrics) == 1
    assert metrics[0][0] == 100
    assert metrics[0][1] is not None


def test_get_recent_metrics_two_records(db_session, test_channel):
    """get_recent_metrics retorna os dois mais recentes (view_count)."""
    repo = VideoRepository(db_session)
    repo.create_or_update("vid006", test_channel.id, total_views=500)
    repo.add_metrics_record("vid006", 100)
    repo.add_metrics_record("vid006", 500)
    metrics = repo.get_recent_metrics("vid006", limit=2)
    assert len(metrics) == 2
    view_counts = [m[0] for m in metrics]
    assert set(view_counts) == {100, 500}
    assert all(m[1] is not None for m in metrics)


def test_list_videos_with_channel(db_session, test_channel):
    """list_videos_with_channel retorna vídeos com channel carregado."""
    repo = VideoRepository(db_session)
    repo.create_or_update("vid007", test_channel.id, title="V7", total_views=100)
    videos = repo.list_videos_with_channel()
    assert len(videos) >= 1
    v = next((x for x in videos if x.id == "vid007"), None)
    assert v is not None
    assert v.channel is not None
    assert v.channel.id == test_channel.id
    assert v.channel.title == "Test Channel"


def test_list_by_channel_ids_outliers_only(db_session, test_channel):
    """list_by_channel_ids com outliers_only=True retorna só is_outlier=True."""
    repo = VideoRepository(db_session)
    repo.create_or_update("vid_norm", test_channel.id, title="Normal", total_views=100)
    repo.create_or_update("vid_out", test_channel.id, title="Outlier", total_views=200)
    # Marcar um como outlier
    v_out = db_session.get(Video, "vid_out")
    v_out.is_outlier = True
    db_session.commit()

    all_videos = repo.list_by_channel_ids([test_channel.id])
    outliers = repo.list_by_channel_ids([test_channel.id], outliers_only=True)
    assert len(all_videos) == 2
    assert len(outliers) == 1
    assert outliers[0].id == "vid_out"
