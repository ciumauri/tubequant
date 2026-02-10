"""Testes do ChannelRepository."""
from uuid import uuid4

import pytest

from app.models.channel import Channel, UserChannel
from app.models.user import User, UserRole
from app.repositories.channel_repository import ChannelRepository


@pytest.fixture
def db_user(db_session):
    user = User(
        email=f"user_{uuid4().hex[:8]}@example.com",
        password_hash="hash",
        role=UserRole.USER,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def sample_channel(db_session):
    ch = Channel(
        id="UCchan_repo_test_123456789",
        title="Repo Test Channel",
        sub_count=5000,
        view_count=100000,
        video_count=50,
    )
    db_session.add(ch)
    db_session.commit()
    db_session.refresh(ch)
    return ch


def test_get_by_id_exists(db_session, sample_channel):
    repo = ChannelRepository(db_session)
    found = repo.get_by_id(sample_channel.id)
    assert found is not None
    assert found.id == sample_channel.id
    assert found.title == sample_channel.title


def test_get_by_id_not_exists(db_session):
    repo = ChannelRepository(db_session)
    assert repo.get_by_id("UCnonexistent") is None


def test_get_or_create_creates(db_session):
    repo = ChannelRepository(db_session)
    ch = repo.get_or_create("UCnew_channel_123", title="New", sub_count=100)
    assert ch.id == "UCnew_channel_123"
    assert ch.title == "New"
    assert ch.sub_count == 100


def test_get_or_create_updates(db_session, sample_channel):
    repo = ChannelRepository(db_session)
    ch = repo.get_or_create(sample_channel.id, title="Updated Title", sub_count=9999)
    assert ch.id == sample_channel.id
    assert ch.title == "Updated Title"
    assert ch.sub_count == 9999


def test_list_by_user_id(db_session, db_user, sample_channel):
    db_session.add(UserChannel(user_id=db_user.id, channel_id=sample_channel.id, category="Tech"))
    db_session.commit()

    repo = ChannelRepository(db_session)
    tuples = repo.list_by_user_id(db_user.id)
    assert len(tuples) == 1
    ch, cat = tuples[0]
    assert ch.id == sample_channel.id
    assert cat == "Tech"


def test_list_all_tracked(db_session, db_user, sample_channel):
    db_session.add(UserChannel(user_id=db_user.id, channel_id=sample_channel.id))
    db_session.commit()

    repo = ChannelRepository(db_session)
    channels = repo.list_all_tracked()
    assert len(channels) >= 1
    ids = [c.id for c in channels]
    assert sample_channel.id in ids


def test_aggregate_by_category(db_session, db_user, sample_channel):
    sample_channel.avg_views_baseline = 500.0
    db_session.commit()
    db_session.add(UserChannel(user_id=db_user.id, channel_id=sample_channel.id, category="Games"))
    db_session.commit()

    repo = ChannelRepository(db_session)
    agg = repo.aggregate_by_category(db_user.id)
    assert len(agg) == 1
    assert agg[0]["category"] == "Games"
    assert agg[0]["total_channels"] == 1
    assert agg[0]["total_videos"] >= 0


def test_aggregate_by_category_ignores_empty(db_session, db_user, sample_channel):
    db_session.add(UserChannel(user_id=db_user.id, channel_id=sample_channel.id, category=""))
    db_session.commit()
    repo = ChannelRepository(db_session)
    agg = repo.aggregate_by_category(db_user.id)
    assert len(agg) == 0


def test_create(db_session):
    repo = ChannelRepository(db_session)
    ch = Channel(id="UCcreate_test_123", title="Create", sub_count=1)
    out = repo.create(ch)
    assert out.id == ch.id
    found = db_session.get(Channel, ch.id)
    assert found is not None


def test_update(db_session, sample_channel):
    repo = ChannelRepository(db_session)
    sample_channel.title = "Updated"
    repo.update(sample_channel)
    db_session.refresh(sample_channel)
    assert sample_channel.title == "Updated"


def test_list_deleted_by_user_id(db_session, db_user, sample_channel):
    sample_channel.is_deleted = True
    db_session.commit()
    db_session.add(UserChannel(user_id=db_user.id, channel_id=sample_channel.id, category="X"))
    db_session.commit()

    repo = ChannelRepository(db_session)
    deleted = repo.list_deleted_by_user_id(db_user.id)
    assert len(deleted) == 1
    ch, cat = deleted[0]
    assert ch.id == sample_channel.id
    assert ch.is_deleted is True
