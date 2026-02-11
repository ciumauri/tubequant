"""Integration tests for video repository filtering."""
import pytest
from datetime import datetime, timedelta
from sqlalchemy.orm import Session

from app.repositories.video_repository import VideoRepository
from app.models.video import Video
from app.models.channel import Channel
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
def test_channel(db: Session, test_user):
    """Create a test channel."""
    channel = Channel(
        id="test_channel_id",
        title="Test Channel",
        user_id=test_user.id,
    )
    db.add(channel)
    db.commit()
    db.refresh(channel)
    return channel


@pytest.fixture
def test_videos(db: Session, test_channel):
    """Create test videos."""
    videos = [
        Video(
            id="video_1",
            title="High VPH Video",
            channel_id=test_channel.id,
            last_vph=5000,
            total_views=100000,
            is_short=True,
            is_outlier=True,
            published_at=datetime.now() - timedelta(days=1),
        ),
        Video(
            id="video_2",
            title="Medium VPH Video",
            channel_id=test_channel.id,
            last_vph=2000,
            total_views=50000,
            is_short=False,
            is_outlier=True,
            published_at=datetime.now() - timedelta(days=5),
        ),
        Video(
            id="video_3",
            title="Low VPH Video",
            channel_id=test_channel.id,
            last_vph=500,
            total_views=10000,
            is_short=False,
            is_outlier=False,
            published_at=datetime.now() - timedelta(days=10),
        ),
    ]
    for video in videos:
        db.add(video)
    db.commit()
    return videos


class TestVideoRepositoryFiltering:
    """Test suite for video repository filtering methods."""

    def test_list_filtered_outliers_only(self, db: Session, test_channel, test_videos):
        """Test filtering outliers only."""
        repo = VideoRepository(db)
        result = repo.list_filtered(
            [test_channel.id],
            outliers_only=True,
        )
        
        assert len(result) == 2
        assert all(v.is_outlier for v in result)

    def test_list_filtered_by_vph_range(self, db: Session, test_channel, test_videos):
        """Test filtering by VPH range."""
        repo = VideoRepository(db)
        result = repo.list_filtered(
            [test_channel.id],
            min_vph=1000,
            max_vph=3000,
        )
        
        assert len(result) == 1
        assert result[0].title == "Medium VPH Video"

    def test_list_filtered_by_is_short(self, db: Session, test_channel, test_videos):
        """Test filtering by video type (short/long)."""
        repo = VideoRepository(db)
        
        # Test shorts only
        result_shorts = repo.list_filtered(
            [test_channel.id],
            is_short=True,
        )
        assert len(result_shorts) == 1
        assert result_shorts[0].is_short is True

        # Test longs only
        result_longs = repo.list_filtered(
            [test_channel.id],
            is_short=False,
        )
        assert len(result_longs) == 2
        assert all(not v.is_short for v in result_longs)

    def test_list_filtered_by_date_range(self, db: Session, test_channel, test_videos):
        """Test filtering by date range."""
        repo = VideoRepository(db)
        date_from = (datetime.now() - timedelta(days=3)).strftime("%Y-%m-%d")
        date_to = datetime.now().strftime("%Y-%m-%d")
        
        result = repo.list_filtered(
            [test_channel.id],
            date_from=date_from,
            date_to=date_to,
        )
        
        assert len(result) == 1
        assert result[0].title == "High VPH Video"

    def test_list_filtered_by_search(self, db: Session, test_channel, test_videos):
        """Test filtering by search query."""
        repo = VideoRepository(db)
        
        result = repo.list_filtered(
            [test_channel.id],
            search="High",
        )
        
        assert len(result) == 1
        assert "High" in result[0].title

    def test_list_filtered_sorting(self, db: Session, test_channel, test_videos):
        """Test sorting options."""
        repo = VideoRepository(db)
        
        # Sort by VPH descending (default)
        result_desc = repo.list_filtered(
            [test_channel.id],
            sort_by="last_vph",
            sort_order="desc",
        )
        assert result_desc[0].last_vph == 5000
        
        # Sort by VPH ascending
        result_asc = repo.list_filtered(
            [test_channel.id],
            sort_by="last_vph",
            sort_order="asc",
        )
        assert result_asc[0].last_vph == 500

    def test_list_filtered_limit(self, db: Session, test_channel, test_videos):
        """Test limit parameter."""
        repo = VideoRepository(db)
        
        result = repo.list_filtered(
            [test_channel.id],
            limit=2,
        )
        
        assert len(result) == 2

    def test_list_filtered_empty_channel_ids(self, db: Session):
        """Test with empty channel IDs list."""
        repo = VideoRepository(db)
        
        result = repo.list_filtered([])
        
        assert result == []

    def test_list_filtered_combined_filters(self, db: Session, test_channel, test_videos):
        """Test combining multiple filters."""
        repo = VideoRepository(db)
        
        result = repo.list_filtered(
            [test_channel.id],
            outliers_only=True,
            min_vph=1000,
            is_short=False,
            sort_by="last_vph",
            sort_order="desc",
            limit=10,
        )
        
        assert len(result) == 1
        assert result[0].title == "Medium VPH Video"
        assert result[0].is_outlier is True
        assert result[0].is_short is False
