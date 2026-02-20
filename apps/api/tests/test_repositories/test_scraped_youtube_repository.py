"""Testes para ScrapedYouTubeRepository."""
import pytest
from datetime import datetime

from app.repositories.scraped_youtube_repository import ScrapedYouTubeRepository
from app.models.scraped_youtube_video import ScrapedYouTubeVideo


class TestScrapedYouTubeRepository:
    """Testes para ScrapedYouTubeRepository."""
    
    def test_add_many_success(self, db_session):
        """Testa inserção de múltiplos vídeos."""
        repo = ScrapedYouTubeRepository(db_session)
        
        items = [
            {
                "video_id": "video1",
                "title": "Video 1",
                "view_count_text": "1K views",
                "channel_title": "Channel 1",
                "thumbnail_url": "http://example.com/thumb1.jpg"
            },
            {
                "video_id": "video2",
                "title": "Video 2",
                "view_count_text": "2K views",
                "channel_title": "Channel 2"
            }
        ]
        
        count = repo.add_many(items, source="search", country="BR")
        
        assert count == 2
        
        # Verificar se foram inseridos
        videos = db_session.query(ScrapedYouTubeVideo).all()
        assert len(videos) == 2
    
    def test_add_many_with_empty_video_id(self, db_session):
        """Testa inserção ignorando itens sem video_id."""
        repo = ScrapedYouTubeRepository(db_session)
        
        items = [
            {
                "video_id": "video1",
                "title": "Video 1"
            },
            {
                "video_id": "",
                "title": "Video 2"
            },
            {
                "video_id": None,
                "title": "Video 3"
            }
        ]
        
        count = repo.add_many(items)
        
        assert count == 1
        
        # Verificar se apenas 1 foi inserido
        videos = db_session.query(ScrapedYouTubeVideo).all()
        assert len(videos) == 1
    
    def test_add_many_with_niche_and_subniche(self, db_session):
        """Testa inserção com niche e subniche."""
        repo = ScrapedYouTubeRepository(db_session)
        
        items = [
            {
                "video_id": "video1",
                "title": "Video 1"
            }
        ]
        
        count = repo.add_many(items, source="Tech", niche_id=1, subniche_id=2)
        
        assert count == 1
        
        video = db_session.query(ScrapedYouTubeVideo).first()
        assert video.niche_id == 1
        assert video.subniche_id == 2
    
    def test_list_recent_no_filters(self, db_session):
        """Testa listagem sem filtros."""
        # Criar alguns vídeos
        video1 = ScrapedYouTubeVideo(
            video_id="video1",
            title="Video 1",
            source="Tech",
            country="BR",
            scraped_at=datetime.now()
        )
        video2 = ScrapedYouTubeVideo(
            video_id="video2",
            title="Video 2",
            source="Games",
            country="US",
            scraped_at=datetime.now()
        )
        db_session.add_all([video1, video2])
        db_session.commit()
        
        repo = ScrapedYouTubeRepository(db_session)
        videos = repo.list_recent(limit=10)
        
        assert len(videos) == 2
    
    def test_list_recent_with_niche_filter(self, db_session):
        """Testa listagem com filtro de niche."""
        video1 = ScrapedYouTubeVideo(
            video_id="video1",
            title="Video 1",
            source="Tech",
            scraped_at=datetime.now()
        )
        video2 = ScrapedYouTubeVideo(
            video_id="video2",
            title="Video 2",
            source="Games",
            scraped_at=datetime.now()
        )
        db_session.add_all([video1, video2])
        db_session.commit()
        
        repo = ScrapedYouTubeRepository(db_session)
        videos = repo.list_recent(limit=10, niche="Tech")
        
        assert len(videos) == 1
        assert videos[0].source == "Tech"
    
    def test_list_recent_with_subniche_filter(self, db_session):
        """Testa listagem com filtro de subniche."""
        video1 = ScrapedYouTubeVideo(
            video_id="video1",
            title="Video 1",
            source="Tech › AI",
            scraped_at=datetime.now()
        )
        video2 = ScrapedYouTubeVideo(
            video_id="video2",
            title="Video 2",
            source="Tech › ML",
            scraped_at=datetime.now()
        )
        db_session.add_all([video1, video2])
        db_session.commit()
        
        repo = ScrapedYouTubeRepository(db_session)
        videos = repo.list_recent(limit=10, subniche="Tech › AI")
        
        assert len(videos) == 1
        assert videos[0].source == "Tech › AI"
    
    def test_list_recent_with_country_filter(self, db_session):
        """Testa listagem com filtro de país."""
        video1 = ScrapedYouTubeVideo(
            video_id="video1",
            title="Video 1",
            country="BR",
            scraped_at=datetime.now()
        )
        video2 = ScrapedYouTubeVideo(
            video_id="video2",
            title="Video 2",
            country="US",
            scraped_at=datetime.now()
        )
        db_session.add_all([video1, video2])
        db_session.commit()
        
        repo = ScrapedYouTubeRepository(db_session)
        videos = repo.list_recent(limit=10, country="BR")
        
        assert len(videos) == 1
        assert videos[0].country == "BR"
    
    def test_list_recent_with_search_filter(self, db_session):
        """Testa listagem com busca por texto."""
        video1 = ScrapedYouTubeVideo(
            video_id="video1",
            title="Python Tutorial",
            channel_title="Tech Channel",
            scraped_at=datetime.now()
        )
        video2 = ScrapedYouTubeVideo(
            video_id="video2",
            title="JavaScript Guide",
            channel_title="Dev Channel",
            scraped_at=datetime.now()
        )
        db_session.add_all([video1, video2])
        db_session.commit()
        
        repo = ScrapedYouTubeRepository(db_session)
        videos = repo.list_recent(limit=10, search="Python")
        
        assert len(videos) == 1
        assert "Python" in videos[0].title
    
    def test_list_recent_with_title_sort(self, db_session):
        """Testa ordenação por título."""
        video1 = ScrapedYouTubeVideo(
            video_id="video1",
            title="Zebra Video",
            scraped_at=datetime.now()
        )
        video2 = ScrapedYouTubeVideo(
            video_id="video2",
            title="Apple Video",
            scraped_at=datetime.now()
        )
        db_session.add_all([video1, video2])
        db_session.commit()
        
        repo = ScrapedYouTubeRepository(db_session)
        videos = repo.list_recent(limit=10, sort="title")
        
        assert len(videos) == 2
        # Deve estar ordenado A-Z
        assert videos[0].title == "Apple Video"
        assert videos[1].title == "Zebra Video"
    
    def test_list_distinct_countries(self, db_session):
        """Testa listagem de países distintos."""
        video1 = ScrapedYouTubeVideo(
            video_id="video1",
            country="BR"
        )
        video2 = ScrapedYouTubeVideo(
            video_id="video2",
            country="US"
        )
        video3 = ScrapedYouTubeVideo(
            video_id="video3",
            country="BR"
        )
        db_session.add_all([video1, video2, video3])
        db_session.commit()
        
        repo = ScrapedYouTubeRepository(db_session)
        countries = repo.list_distinct_countries()
        
        assert len(countries) == 2
        assert "BR" in countries
        assert "US" in countries
    
    def test_list_distinct_sources(self, db_session):
        """Testa listagem de sources distintos."""
        video1 = ScrapedYouTubeVideo(
            video_id="video1",
            source="Tech"
        )
        video2 = ScrapedYouTubeVideo(
            video_id="video2",
            source="Games"
        )
        video3 = ScrapedYouTubeVideo(
            video_id="video3",
            source="Tech"
        )
        db_session.add_all([video1, video2, video3])
        db_session.commit()
        
        repo = ScrapedYouTubeRepository(db_session)
        sources = repo.list_distinct_sources()
        
        assert len(sources) == 2
        assert "Tech" in sources
        assert "Games" in sources
    
    def test_list_sources_with_counts(self, db_session):
        """Testa listagem de sources com contagens."""
        video1 = ScrapedYouTubeVideo(
            video_id="video1",
            source="Tech"
        )
        video2 = ScrapedYouTubeVideo(
            video_id="video2",
            source="Tech"
        )
        video3 = ScrapedYouTubeVideo(
            video_id="video3",
            source="Games"
        )
        db_session.add_all([video1, video2, video3])
        db_session.commit()
        
        repo = ScrapedYouTubeRepository(db_session)
        sources_with_counts = repo.list_sources_with_counts()
        
        assert len(sources_with_counts) == 2
        # Verificar contagens
        source_dict = dict(sources_with_counts)
        assert source_dict.get("Tech") == 2
        assert source_dict.get("Games") == 1
