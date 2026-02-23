"""Testes do ChannelSnapshotRepository: snapshots diários de métricas."""
from datetime import date, datetime, timedelta
from uuid import uuid4

import pytest

from app.models.channel import Channel, ChannelMetricsSnapshot, UserChannel
from app.models.user import User, UserRole
from app.repositories.channel_snapshot_repository import ChannelSnapshotRepository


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
        id="UCtest123456789012345678",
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


def test_upsert_today_create(db_session, test_channel):
    """Testa criação de snapshot do dia."""
    repo = ChannelSnapshotRepository(db_session)
    snapshot = repo.upsert_today(
        test_channel.id,
        view_count=50000,
        sub_count=1000,
        video_count=10,
    )
    assert snapshot.channel_id == test_channel.id
    assert snapshot.snapshot_date == date.today()
    assert snapshot.view_count == 50000
    assert snapshot.sub_count == 1000
    assert snapshot.video_count == 10


def test_upsert_today_update(db_session, test_channel):
    """Testa atualização de snapshot existente do mesmo dia."""
    repo = ChannelSnapshotRepository(db_session)
    # Cria primeiro snapshot
    repo.upsert_today(
        test_channel.id,
        view_count=50000,
        sub_count=1000,
        video_count=10,
    )
    # Atualiza no mesmo dia
    snapshot = repo.upsert_today(
        test_channel.id,
        view_count=51000,
        sub_count=1050,
        video_count=11,
    )
    assert snapshot.view_count == 51000
    assert snapshot.sub_count == 1050
    assert snapshot.video_count == 11
    # Verifica que só existe um snapshot
    all_snapshots = db_session.query(ChannelMetricsSnapshot).filter_by(channel_id=test_channel.id).all()
    assert len(all_snapshots) == 1


def test_get_snapshot_existing(db_session, test_channel):
    """Testa busca de snapshot existente."""
    repo = ChannelSnapshotRepository(db_session)
    repo.upsert_today(
        test_channel.id,
        view_count=50000,
        sub_count=1000,
        video_count=10,
    )
    snapshot = repo.get_snapshot(test_channel.id, date.today())
    assert snapshot is not None
    assert snapshot.view_count == 50000


def test_get_snapshot_nonexistent(db_session, test_channel):
    """Testa busca de snapshot inexistente."""
    repo = ChannelSnapshotRepository(db_session)
    snapshot = repo.get_snapshot(test_channel.id, date.today())
    assert snapshot is None


def test_get_growth_7d_success(db_session, test_channel):
    """Testa cálculo de crescimento em 7 dias com dados completos."""
    repo = ChannelSnapshotRepository(db_session)
    today = date.today()
    past = today - timedelta(days=7)

    # Cria snapshot de 7 dias atrás
    past_snapshot = ChannelMetricsSnapshot(
        channel_id=test_channel.id,
        snapshot_date=past,
        view_count=40000,
        sub_count=900,
        video_count=8,
    )
    db_session.add(past_snapshot)
    db_session.commit()

    # Cria snapshot de hoje
    repo.upsert_today(
        test_channel.id,
        view_count=50000,
        sub_count=1000,
        video_count=10,
    )

    growth = repo.get_growth_7d(test_channel.id)
    assert growth is not None
    views_gained, subs_gained = growth
    assert views_gained == 10000  # 50000 - 40000
    assert subs_gained == 100  # 1000 - 900


def test_get_growth_7d_missing_data(db_session, test_channel):
    """Testa crescimento quando falta snapshot de 7 dias atrás."""
    repo = ChannelSnapshotRepository(db_session)
    repo.upsert_today(
        test_channel.id,
        view_count=50000,
        sub_count=1000,
        video_count=10,
    )
    growth = repo.get_growth_7d(test_channel.id)
    assert growth is None


def test_get_views_gained_30d_success(db_session, test_channel):
    """Testa views ganhas nos últimos 30 dias (para estimativa de ganhos)."""
    repo = ChannelSnapshotRepository(db_session)
    today = date.today()
    past = today - timedelta(days=30)
    for snapshot_date, view_count in [(today, 100_000), (past, 60_000)]:
        s = ChannelMetricsSnapshot(
            channel_id=test_channel.id,
            snapshot_date=snapshot_date,
            view_count=view_count,
            sub_count=1000,
            video_count=10,
        )
        db_session.add(s)
    db_session.commit()
    gained = repo.get_views_gained_30d(test_channel.id)
    assert gained == 40_000


def test_get_views_gained_30d_missing_data(db_session, test_channel):
    """Testa que retorna None quando não há snapshot há 30 dias."""
    repo = ChannelSnapshotRepository(db_session)
    repo.upsert_today(
        test_channel.id,
        view_count=50_000,
        sub_count=1000,
        video_count=10,
    )
    assert repo.get_views_gained_30d(test_channel.id) is None


def test_get_growth_7d_negative_views(db_session, test_channel):
    """Testa que views_gained nunca é negativo (máximo 0)."""
    repo = ChannelSnapshotRepository(db_session)
    today = date.today()
    past = today - timedelta(days=7)

    # Snapshot passado com mais views (caso raro de correção de dados)
    past_snapshot = ChannelMetricsSnapshot(
        channel_id=test_channel.id,
        snapshot_date=past,
        view_count=50000,
        sub_count=900,
        video_count=10,
    )
    db_session.add(past_snapshot)
    db_session.commit()

    repo.upsert_today(
        test_channel.id,
        view_count=40000,  # Menos views hoje
        sub_count=1000,
        video_count=10,
    )

    growth = repo.get_growth_7d(test_channel.id)
    assert growth is not None
    views_gained, subs_gained = growth
    assert views_gained == 0  # Não pode ser negativo
    assert subs_gained == 100


def test_get_timeline_data_empty_channel_ids(db_session):
    """get_timeline_data com lista vazia retorna lista vazia."""
    repo = ChannelSnapshotRepository(db_session)
    result = repo.get_timeline_data([], datetime.utcnow())
    assert result == []


def test_get_timeline_data_returns_snapshots_in_range(db_session, test_channel):
    """get_timeline_data retorna snapshots desde cutoff_date."""
    repo = ChannelSnapshotRepository(db_session)
    today = date.today()
    # Dois snapshots: hoje e há 5 dias
    repo.upsert_today(test_channel.id, view_count=50000, sub_count=1000, video_count=10)
    past_date = today - timedelta(days=5)
    past_snap = ChannelMetricsSnapshot(
        channel_id=test_channel.id,
        snapshot_date=past_date,
        view_count=40000,
        sub_count=900,
        video_count=9,
    )
    db_session.add(past_snap)
    db_session.commit()

    cutoff = datetime.combine(today - timedelta(days=10), datetime.min.time())
    result = repo.get_timeline_data([test_channel.id], cutoff)
    assert len(result) >= 2
    dates = {s.snapshot_date for s in result}
    assert today in dates
    assert past_date in dates


def test_get_timeline_data_respects_cutoff(db_session, test_channel):
    """get_timeline_data não retorna snapshots anteriores ao cutoff."""
    repo = ChannelSnapshotRepository(db_session)
    today = date.today()
    old_date = today - timedelta(days=20)
    old_snap = ChannelMetricsSnapshot(
        channel_id=test_channel.id,
        snapshot_date=old_date,
        view_count=30000,
        sub_count=800,
        video_count=8,
    )
    db_session.add(old_snap)
    db_session.commit()

    cutoff = today - timedelta(days=10)
    cutoff_dt = datetime.combine(cutoff, datetime.min.time())
    result = repo.get_timeline_data([test_channel.id], cutoff_dt)
    # Só deve ter snapshots >= cutoff; o de 20 dias atrás não entra
    for s in result:
        assert s.snapshot_date >= cutoff
    assert not any(s.snapshot_date == old_date for s in result)


def test_get_recent_snapshots_ordered_asc(db_session, test_channel):
    """get_recent_snapshots retorna snapshots ordenados do mais antigo ao mais recente."""
    repo = ChannelSnapshotRepository(db_session)
    today = date.today()
    repo.upsert_today(test_channel.id, view_count=50000, sub_count=1000, video_count=10)
    yesterday = today - timedelta(days=1)
    snap_yesterday = ChannelMetricsSnapshot(
        channel_id=test_channel.id,
        snapshot_date=yesterday,
        view_count=49000,
        sub_count=990,
        video_count=10,
    )
    db_session.add(snap_yesterday)
    db_session.commit()

    result = repo.get_recent_snapshots(test_channel.id, days=7)
    assert len(result) >= 2
    dates = [s.snapshot_date for s in result]
    assert dates == sorted(dates)


def test_get_recent_snapshots_respects_days(db_session, test_channel):
    """get_recent_snapshots só retorna snapshots nos últimos N dias."""
    repo = ChannelSnapshotRepository(db_session)
    repo.upsert_today(test_channel.id, view_count=50000, sub_count=1000, video_count=10)

    result = repo.get_recent_snapshots(test_channel.id, days=7)
    assert len(result) >= 1
    end_date = date.today()
    start_date = end_date - timedelta(days=7)
    for s in result:
        assert start_date <= s.snapshot_date <= end_date


def test_get_history_empty(db_session, test_channel):
    """get_history sem snapshots retorna lista vazia (ou só os que existem)."""
    repo = ChannelSnapshotRepository(db_session)
    result = repo.get_history(test_channel.id, days=30)
    assert isinstance(result, list)
    assert len(result) == 0


def test_get_history_returns_ordered_desc(db_session, test_channel):
    """get_history retorna snapshots ordenados por data desc."""
    repo = ChannelSnapshotRepository(db_session)
    today = date.today()
    repo.upsert_today(test_channel.id, view_count=50000, sub_count=1000, video_count=10)
    past = today - timedelta(days=3)
    snap = ChannelMetricsSnapshot(
        channel_id=test_channel.id,
        snapshot_date=past,
        view_count=40000,
        sub_count=950,
        video_count=9,
    )
    db_session.add(snap)
    db_session.commit()

    result = repo.get_history(test_channel.id, days=30)
    assert len(result) >= 2
    dates = [s.snapshot_date for s in result]
    assert dates == sorted(dates, reverse=True)
