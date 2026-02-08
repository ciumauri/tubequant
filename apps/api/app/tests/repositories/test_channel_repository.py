"""Tests for channel repository."""
import pytest
from datetime import datetime, timedelta
from sqlalchemy.orm import Session

from app.repositories.channel_repository import ChannelRepository
from app.repositories.channel_snapshot_repository import ChannelSnapshotRepository
from app.models.channel import Channel
from app.models.channel_snapshot import ChannelMetricsSnapshot
from app.models.user import User


@pytest.fixture
def test_user(db: Session):
    """Create a test user."""
    user = User(email="test@example.com", hashed_password="hashed")
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture
def test_channels(db: Session, test_user):
    """Create test channels."""
    channels = [
        Channel(
            id="channel_1",
            title="Active Channel 1",
            user_id=test_user.id,
            is_deleted=False,
        ),
        Channel(
            id="channel_2",
            title="Active Channel 2",
            user_id=test_user.id,
            is_deleted=False,
        ),
        Channel(
            id="channel_3",
            title="Deleted Channel",
            user_id=test_user.id,
            is_deleted=True,
            deleted_at=datetime.now(),
        ),
    ]
    for channel in channels:
        db.add(channel)
    db.commit()
    return channels


@pytest.fixture
def test_snapshots(db: Session, test_channels):
    """Create test snapshots."""
    today = datetime.now().date()
    snapshots = [
        # Channel 1 - growing
        ChannelMetricsSnapshot(
            channel_id="channel_1",
            date=today - timedelta(days=7),
            view_count=10000,
            sub_count=1000,
        ),
        ChannelMetricsSnapshot(
            channel_id="channel_1",
            date=today,
            view_count=15000,
            sub_count=1200,
        ),
        # Channel 2 - stable
        ChannelMetricsSnapshot(
            channel_id="channel_2",
            date=today - timedelta(days=7),
            view_count=5000,
            sub_count=500,
        ),
        ChannelMetricsSnapshot(
            channel_id="channel_2",
            date=today,
            view_count=5100,
            sub_count=510,
        ),
    ]
    for snapshot in snapshots:
        db.add(snapshot)
    db.commit()
    return snapshots


class TestChannelRepository:
    """Test suite for channel repository."""

    def test_list_by_user_id(self, db: Session, test_user, test_channels):
        """Test listing channels by user ID."""
        repo = ChannelRepository(db)
        result = repo.list_by_user_id(test_user.id)
        
        # Should only return active channels
        assert len(result) == 2
        assert all(not c.is_deleted for c, _ in result)

    def test_list_deleted_by_user_id(self, db: Session, test_user, test_channels):
        """Test listing deleted channels."""
        repo = ChannelRepository(db)
        result = repo.list_deleted_by_user_id(test_user.id)
        
        assert len(result) == 1
        assert result[0].is_deleted is True

    def test_get_by_id(self, db: Session, test_channels):
        """Test getting channel by ID."""
        repo = ChannelRepository(db)
        result = repo.get_by_id("channel_1")
        
        assert result is not None
        assert result.title == "Active Channel 1"

    def test_get_by_id_not_found(self, db: Session):
        """Test getting non-existent channel."""
        repo = ChannelRepository(db)
        result = repo.get_by_id("non_existent")
        
        assert result is None


class TestChannelSnapshotRepository:
    """Test suite for channel snapshot repository."""

    def test_get_snapshot(self, db: Session, test_channels, test_snapshots):
        """Test getting snapshot for specific date."""
        repo = ChannelSnapshotRepository(db)
        today = datetime.now().date()
        
        result = repo.get_snapshot("channel_1", today)
        
        assert result is not None
        assert result.view_count == 15000
        assert result.sub_count == 1200

    def test_get_snapshot_not_found(self, db: Session, test_channels):
        """Test getting snapshot for date without data."""
        repo = ChannelSnapshotRepository(db)
        yesterday = datetime.now().date() - timedelta(days=1)
        
        result = repo.get_snapshot("channel_1", yesterday)
        
        assert result is None

    def test_get_growth_7d(self, db: Session, test_channels, test_snapshots):
        """Test calculating 7-day growth."""
        repo = ChannelSnapshotRepository(db)
        
        views_gained, subs_gained = repo.get_growth_7d("channel_1")
        
        assert views_gained == 5000  # 15000 - 10000
        assert subs_gained == 200    # 1200 - 1000

    def test_get_growth_7d_no_data(self, db: Session, test_channels):
        """Test growth calculation with no snapshot data."""
        repo = ChannelSnapshotRepository(db)
        
        result = repo.get_growth_7d("non_existent")
        
        assert result is None

    def test_get_history(self, db: Session, test_channels, test_snapshots):
        """Test getting snapshot history."""
        repo = ChannelSnapshotRepository(db)
        today = datetime.now().date()
        from_date = today - timedelta(days=7)
        
        result = repo.get_history("channel_1", from_date, today)
        
        assert len(result) == 2
        assert all(s.channel_id == "channel_1" for s in result)
