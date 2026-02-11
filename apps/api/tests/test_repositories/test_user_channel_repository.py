"""Testes do UserChannelRepository."""
from uuid import uuid4

import pytest

from app.models.channel import Channel, UserChannel
from app.models.user import User, UserRole
from app.repositories.user_channel_repository import UserChannelRepository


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
        id="UCuc_repo_test_123456789",
        title="UC Repo Channel",
        sub_count=1000,
        view_count=50000,
        video_count=20,
    )
    db_session.add(ch)
    db_session.commit()
    db_session.refresh(ch)
    return ch


def test_add(db_session, db_user, sample_channel):
    repo = UserChannelRepository(db_session)
    link = repo.add(db_user.id, sample_channel.id, category="Tecnologia")
    assert link.user_id == db_user.id
    assert link.channel_id == sample_channel.id
    assert link.category == "Tecnologia"


def test_remove(db_session, db_user, sample_channel):
    repo = UserChannelRepository(db_session)
    repo.add(db_user.id, sample_channel.id)
    repo.remove(db_user.id, sample_channel.id)
    assert repo.get(db_user.id, sample_channel.id) is None


def test_get_exists(db_session, db_user, sample_channel):
    repo = UserChannelRepository(db_session)
    repo.add(db_user.id, sample_channel.id, category="Games")
    link = repo.get(db_user.id, sample_channel.id)
    assert link is not None
    assert link.category == "Games"


def test_get_not_exists(db_session, db_user, sample_channel):
    repo = UserChannelRepository(db_session)
    assert repo.get(db_user.id, sample_channel.id) is None


def test_list_channels_by_user_id(db_session, db_user, sample_channel):
    repo = UserChannelRepository(db_session)
    repo.add(db_user.id, sample_channel.id, category="Music")
    tuples = repo.list_channels_by_user_id(db_user.id)
    assert len(tuples) == 1
    ch, cat = tuples[0]
    assert ch.id == sample_channel.id
    assert cat == "Music"


def test_list_channel_ids_by_user_id(db_session, db_user, sample_channel):
    repo = UserChannelRepository(db_session)
    repo.add(db_user.id, sample_channel.id)
    ids = repo.list_channel_ids_by_user_id(db_user.id)
    assert sample_channel.id in ids


def test_update_category(db_session, db_user, sample_channel):
    repo = UserChannelRepository(db_session)
    repo.add(db_user.id, sample_channel.id, category="Old")
    updated = repo.update_category(db_user.id, sample_channel.id, "New")
    assert updated is not None
    assert updated.category == "New"
    assert repo.get(db_user.id, sample_channel.id).category == "New"


def test_update_category_not_found(db_session, db_user, sample_channel):
    repo = UserChannelRepository(db_session)
    assert repo.update_category(db_user.id, sample_channel.id, "X") is None


def test_exists_true(db_session, db_user, sample_channel):
    repo = UserChannelRepository(db_session)
    repo.add(db_user.id, sample_channel.id)
    assert repo.exists(db_user.id, sample_channel.id) is True


def test_exists_false(db_session, db_user, sample_channel):
    repo = UserChannelRepository(db_session)
    assert repo.exists(db_user.id, sample_channel.id) is False
