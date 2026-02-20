"""Testes unitários para StarterService e componentes relacionados."""
import pytest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime, timezone
from sqlalchemy.orm import Session

from app.services.starter_service import StarterService, ScoringEngine
from app.services.niche_classifier import NicheClassifier
from app.services.cache_service import CacheService, StarterCacheService
from app.models.niche import Niche, Subniche, NicheScore, SubnicheScore
from app.models.video import Video
from app.models.channel import Channel
from app.models.user import User
from app.repositories.niche_repository import NicheRepository, SubnicheRepository


@pytest.fixture
def mock_db():
    """Mock do banco de dados."""
    return Mock(spec=Session)


@pytest.fixture
def mock_redis():
    """Mock do cliente Redis."""
    return Mock()


@pytest.fixture
def sample_niche():
    """Nicho de exemplo para testes."""
    return Niche(
        id=1,
        name="Tecnologia",
        category="Tech",
        description="Conteúdo sobre tecnologia",
        created_at=datetime.now(timezone.utc)
    )


@pytest.fixture
def sample_subniche():
    """Subnicho de exemplo para testes."""
    return Subniche(
        id=1,
        niche_id=1,
        name="Programação",
        description="Conteúdo sobre programação",
        created_at=datetime.now(timezone.utc)
    )


@pytest.fixture
def sample_video():
    """Vídeo de exemplo para testes."""
    return Video(
        id="video123",
        channel_id="channel123",
        title="Como aprender Python do zero",
        total_views=50000,
        is_outlier=True,
        published_at=datetime.now(timezone.utc)
    )


@pytest.fixture
def sample_channel():
    """Canal de exemplo para testes."""
    return Channel(
        id="channel123",
        title="Canal de Tech",
        sub_count=10000,
        view_count=1000000
    )


class TestScoringEngine:
    """Testes para ScoringEngine."""
    
    def test_calculate_niche_score_basic(self, mock_db, sample_niche):
        """Testa cálculo básico de score de niche."""
        with patch('app.repositories.user_channel_repository.UserChannelRepository') as mock_uc_repo_cls:
            with patch('app.repositories.video_repository.VideoRepository') as mock_video_repo_cls:
                with patch('app.repositories.cpm_repository.CPMRepository') as mock_cpm_repo_cls:
                    
                    # Mock dos repositórios
                    mock_uc_repo = Mock()
                    mock_uc_repo.get_all_with_categories.return_value = []
                    mock_uc_repo_cls.return_value = mock_uc_repo
                    
                    mock_video_repo = Mock()
                    mock_video_repo.list_by_channel_ids.return_value = []
                    mock_video_repo_cls.return_value = mock_video_repo
                    
                    mock_cpm_repo = Mock()
                    mock_cpm_repo.get_by_country.return_value = Mock(cpm=2.0)
                    mock_cpm_repo_cls.return_value = mock_cpm_repo
                    
                    engine = ScoringEngine(mock_db)
                    score = engine.calculate_niche_score(sample_niche.id)
                    
                    # Score deve estar entre 0 e 100
                    assert 0 <= score <= 100
                    assert isinstance(score, float)
    
    def test_calculate_growth_score_with_channels(self, mock_db):
        """Testa cálculo de growth score com canais válidos."""
        with patch('app.repositories.user_channel_repository.UserChannelRepository') as mock_uc_repo_cls:
            # Mock de canais com boas métricas
            mock_channel = Mock()
            mock_channel.view_count = 1000000
            mock_channel.sub_count = 50000
            
            mock_uc = Mock()
            mock_uc.channel = mock_channel
            mock_uc.category = "tecnologia"
            
            mock_uc_repo = Mock()
            mock_uc_repo.get_all_with_categories.return_value = [mock_uc]
            mock_uc_repo_cls.return_value = mock_uc_repo
            
            with patch.object(ScoringEngine, '_category_matches_niche', return_value=True):
                engine = ScoringEngine(mock_db)
                score = engine._calculate_growth_score(1)
                
                # Deve ter score decente com essas métricas
                assert score >= 30
                assert score <= 100
    
    def test_calculate_outlier_score_with_videos(self, mock_db):
        """Testa cálculo de outlier score com vídeos."""
        with patch('app.repositories.user_channel_repository.UserChannelRepository') as mock_uc_repo_cls:
            with patch('app.repositories.video_repository.VideoRepository') as mock_video_repo_cls:
                
                # Mock de canal
                mock_channel = Mock()
                mock_channel.id = "channel123"
                
                mock_uc = Mock()
                mock_uc.channel = mock_channel
                mock_uc.category = "tecnologia"
                
                # Mock de vídeos com 20% de outliers
                mock_videos = [
                    Mock(is_outlier=True),
                    Mock(is_outlier=False),
                    Mock(is_outlier=True),
                    Mock(is_outlier=False),
                    Mock(is_outlier=False)
                ]
                
                mock_uc_repo = Mock()
                mock_uc_repo.get_all_with_categories.return_value = [mock_uc]
                mock_uc_repo_cls.return_value = mock_uc_repo
                
                mock_video_repo = Mock()
                mock_video_repo.list_by_channel_ids.return_value = mock_videos
                mock_video_repo_cls.return_value = mock_video_repo
                
                with patch.object(ScoringEngine, '_category_matches_niche', return_value=True):
                    engine = ScoringEngine(mock_db)
                    score = engine._calculate_outlier_score(1)
                    
                    # 20% de outliers deve dar bom score
                    assert score >= 40
                    assert score <= 100


class TestNicheClassifier:
    """Testes para NicheClassifier."""
    
    def test_classify_video_tech_content(self, mock_db, sample_video):
        """Testa classificação de vídeo de tecnologia."""
        with patch('app.services.niche_classifier.NicheRepository') as mock_niche_repo:
            with patch('app.services.niche_classifier.SubnicheRepository') as mock_subniche_repo:
                
                # Mock de niche encontrado
                mock_niche = Mock()
                mock_niche.id = 1
                mock_niche.name = "Tecnologia"
                mock_niche_repo.return_value.get_by_name.return_value = mock_niche
                mock_niche_repo.return_value.get_all.return_value = [mock_niche]
                
                # Mock de subniches
                mock_subniche = Mock()
                mock_subniche.id = 1
                mock_subniche.name = "Programação"
                mock_subniche_repo.return_value.get_by_niche_id.return_value = [mock_subniche]
                
                classifier = NicheClassifier(mock_db)
                niche_id, subniche_id = classifier.classify_video(sample_video)
                
                # Deve classificar como Tecnologia/Programação
                assert niche_id == 1
                assert subniche_id == 1
    
    def test_classify_video_no_match(self, mock_db):
        """Testa classificação de vídeo sem correspondência."""
        video = Video(
            id="video456",
            channel_id="channel456",
            title="Conteúdo genérico",
            total_views=1000,
            is_outlier=False
        )
        
        with patch('app.services.niche_classifier.NicheRepository') as mock_niche_repo:
            mock_niche_repo.return_value.get_by_name.return_value = None
            mock_niche_repo.return_value.get_all.return_value = []
            
            classifier = NicheClassifier(mock_db)
            niche_id, subniche_id = classifier.classify_video(video)
            
            # Não deve classificar
            assert niche_id is None
            assert subniche_id is None
    
    def test_batch_classify_videos(self, mock_db):
        """Testa classificação em lote de vídeos."""
        videos = [
            Video(id="v1", title="Python tutorial", channel_id="c1"),
            Video(id="v2", title="JavaScript guide", channel_id="c2"),
            Video(id="v3", title="Cooking recipe", channel_id="c3")
        ]
        
        with patch.object(NicheClassifier, 'classify_video') as mock_classify:
            mock_classify.side_effect = [(1, 1), (1, 2), (2, 3)]
            
            classifier = NicheClassifier(mock_db)
            results = classifier.batch_classify_videos(videos)
            
            assert len(results) == 3
            assert results["v1"] == (1, 1)
            assert results["v2"] == (1, 2)
            assert results["v3"] == (2, 3)


class TestCacheService:
    """Testes para CacheService."""
    
    def test_memory_cache_set_and_get(self):
        """Testa set e get no cache de memória."""
        cache = CacheService(redis_client=None)
        
        # Test set
        result = cache.set("test_key", {"data": "test_value"}, ttl=60)
        assert result is True
        
        # Test get
        value = cache.get("test_key")
        assert value == {"data": "test_value"}
    
    def test_memory_cache_expiration(self):
        """Testa expiração do cache de memória."""
        cache = CacheService(redis_client=None)
        
        # Set com TTL curto
        cache.set("expire_key", "expire_value", ttl=1)
        
        # Deve encontrar
        value = cache.get("expire_key")
        assert value == "expire_value"
        
        # Simular expiração (mock do datetime)
        with patch('app.services.cache_service.datetime') as mock_datetime:
            mock_datetime.utcnow.return_value = datetime.now().timestamp() + 2
            
            # Não deve encontrar (expirado)
            value = cache.get("expire_key")
            assert value is None
    
    def test_redis_cache_fallback(self, mock_redis):
        """Testa fallback para Redis quando disponível."""
        cache = CacheService(redis_client=mock_redis)
        
        # Mock Redis
        mock_redis.get.return_value = '{"data": "redis_value"}'
        mock_redis.setex.return_value = True
        
        # Test get
        value = cache.get("redis_key")
        assert value == {"data": "redis_value"}
        mock_redis.get.assert_called_once_with("redis_key")
        
        # Test set
        result = cache.set("redis_key", {"data": "new_value"})
        assert result is True
        mock_redis.setex.assert_called_once()


class TestStarterService:
    """Testes para StarterService."""
    
    def test_service_initialization(self, mock_db):
        """Testa inicialização do serviço."""
        service = StarterService(mock_db)
        
        assert service.db is mock_db
        assert service.scoring_engine is not None
        assert service.niche_classifier is not None
        assert service.cache is not None
        assert service.niche_repo is not None
        assert service.subniche_repo is not None
    
    def test_classify_video_integration(self, mock_db, sample_video):
        """Testa integração de classificação de vídeo."""
        service = StarterService(mock_db)
        
        with patch.object(service.niche_classifier, 'classify_video') as mock_classify:
            mock_classify.return_value = (1, 2)
            
            # Mock do db.get para retornar o vídeo
            mock_db.get.return_value = sample_video
                
            niche_id, subniche_id = service.classify_video("video123")
                
            assert niche_id == 1
            assert subniche_id == 2
            mock_classify.assert_called_once_with(sample_video)
    
    def test_batch_classify_videos(self, mock_db):
        """Testa classificação em lote."""
        service = StarterService(mock_db)
        video_ids = ["v1", "v2", "v3"]
        
        mock_videos = [
            Mock(id="v1"),
            Mock(id="v2"), 
            Mock(id="v3")
        ]
        
        with patch.object(service.niche_classifier, 'batch_classify_videos') as mock_batch:
            mock_batch.return_value = {
                "v1": (1, 1),
                "v2": (1, 2),
                "v3": (2, 3)
            }
            
            # Mock do db.get para retornar os vídeos
            def mock_get(model, video_id):
                if video_id == "v1":
                    return mock_videos[0]
                elif video_id == "v2":
                    return mock_videos[1]
                elif video_id == "v3":
                    return mock_videos[2]
                return None
            
            mock_db.get.side_effect = mock_get
            
            results = service.batch_classify_videos(video_ids)
            
            assert len(results) == 3
            assert results["v1"] == (1, 1)
            assert results["v2"] == (1, 2)
            assert results["v3"] == (2, 3)
    
    def test_get_classifier_stats(self, mock_db):
        """Testa obtenção de estatísticas do classificador."""
        service = StarterService(mock_db)
        
        with patch.object(service.niche_classifier, 'get_classification_stats') as mock_stats:
            mock_stats.return_value = {
                "total_niches": 10,
                "total_subniches": 25,
                "niche_keywords_count": 50,
                "subniche_keywords_count": 100
            }
            
            stats = service.get_classifier_stats()
            
            assert stats["total_niches"] == 10
            assert stats["total_subniches"] == 25
            assert stats["niche_keywords_count"] == 50
            assert stats["subniche_keywords_count"] == 100
    
    def test_recommendations_cache_hit(self, mock_db):
        """Testa cache hit nas recomendações."""
        service = StarterService(mock_db)
        
        # Mock de cache hit
        cached_data = {
            "niches": [{"id": 1, "name": "Tecnologia"}],
            "subniches": [{"id": 1, "name": "Programação"}]
        }
        
        with patch.object(service.cache, 'get_recommendations') as mock_cache_get:
            mock_cache_get.return_value = cached_data
            
            niches, subniches = service.get_recommendations("income", "BR", 10)
            
            # Deve retornar do cache sem consultar banco
            assert niches == cached_data["niches"]
            assert subniches == cached_data["subniches"]
            mock_cache_get.assert_called_once_with("income", "BR", 10)
    
    def test_recommendations_cache_miss(self, mock_db):
        """Testa cache miss nas recomendações."""
        service = StarterService(mock_db)
        
        with patch.object(service.cache, 'get_recommendations') as mock_cache_get:
            with patch.object(service.cache, 'set_recommendations') as mock_cache_set:
                with patch.object(service.niche_score_repo, 'get_top_niches') as mock_scores:
                    with patch.object(service.niche_repo, 'get_by_id') as mock_niche:
                        with patch.object(service.subniche_score_repo, 'get_top_subniches') as mock_subniche_scores:
                            with patch.object(service.subniche_repo, 'get_by_niche_id') as mock_subniche_by_niche:
                                with patch.object(service.subniche_repo, 'get_by_id') as mock_subniche:
                                    
                                    # Cache miss
                                    mock_cache_get.return_value = None
                                    
                                    # Mock de dados - precisa ter todos os campos que NicheScore tem
                                    mock_score = Mock()
                                    mock_score.niche_id = 1
                                    mock_score.score = 80.0  # Score principal
                                    mock_score.competition_score = 70.0
                                    mock_score.growth_score = 80.0
                                    mock_score.monetization_score = 75.0
                                    mock_score.outlier_rate = 15.0
                                    mock_score.avg_vph = 1000.0
                                    mock_score.calculated_at = datetime.now(timezone.utc)
                                    mock_scores.return_value = [mock_score]
                                    
                                    mock_niche_obj = Mock()
                                    mock_niche_obj.id = 1
                                    mock_niche_obj.name = "Tecnologia"
                                    mock_niche_obj.category = "Tech"
                                    mock_niche_obj.description = "Tech content"
                                    mock_niche_obj.created_at = datetime.now()
                                    mock_niche.return_value = mock_niche_obj
                                    
                                    # Mock de subniches - precisa retornar lista vazia
                                    mock_subniche_scores.return_value = []
                                    # get_by_niche_id é chamado para cada niche, precisa retornar lista vazia
                                    mock_subniche_by_niche.return_value = []
                                    # get_by_id também pode ser chamado mas não precisa retornar nada já que a lista está vazia
                                    mock_subniche.return_value = None
                                    
                                    niches, subniches = service.get_recommendations("income", "BR", 10)
                                    
                                    # Deve consultar banco e salvar no cache
                                    assert len(niches) == 1
                                    # niches[0] é um NicheWithScore (objeto), não um dict
                                    assert niches[0].id == 1
                                    mock_cache_set.assert_called_once()
                                    
                                    # Verificar se os dados foram cacheados corretamente
                                    cache_args = mock_cache_set.call_args[0]
                                    assert cache_args[0] == "income"  # goal
                                    assert cache_args[1] == "BR"     # country
                                    assert cache_args[2] == 10        # time_hours
                                    assert "niches" in cache_args[3]
                                    assert "subniches" in cache_args[3]


if __name__ == "__main__":
    pytest.main([__file__])
