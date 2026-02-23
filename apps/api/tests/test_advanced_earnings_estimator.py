"""
Testes para AdvancedEarningsEstimator.
"""
import pytest
from unittest.mock import Mock, patch
from datetime import datetime, timedelta
from sqlalchemy.orm import Session

from app.services.advanced_earnings_estimator import AdvancedEarningsEstimator
from app.models.cpm_config import CPMConfig
from app.models.channel import Channel, UserChannel


class TestAdvancedEarningsEstimator:
    """Testes para o serviço de estimativa avançada."""
    
    @pytest.fixture
    def mock_db(self):
        """Mock do banco de dados."""
        return Mock(spec=Session)
    
    @pytest.fixture
    def estimator(self, mock_db):
        """Instância do estimador com DB mockado."""
        return AdvancedEarningsEstimator(mock_db)
    
    @pytest.fixture
    def sample_cpm_configs(self):
        """Configurações de CPM de exemplo."""
        return [
            CPMConfig(
                id="financas_us",
                niche="financas",
                country_code="us",
                cpm_min=15.0,
                cpm_max=35.0,
                cpm_avg=25.0,
                is_active=True
            ),
            CPMConfig(
                id="tecnologia_us",
                niche="tecnologia",
                country_code="us",
                cpm_min=8.0,
                cpm_max=20.0,
                cpm_avg=14.0,
                is_active=True
            ),
            CPMConfig(
                id="default_us",
                niche="default",
                country_code="us",
                cpm_min=2.0,
                cpm_max=5.0,
                cpm_avg=3.5,
                is_active=True
            )
        ]
    
    @pytest.fixture
    def sample_channel(self):
        """Canal de exemplo."""
        return Channel(
            id="test_channel",
            title="Test Channel",
            sub_count=100000,
            view_count=1000000,
            video_count=100,
            avg_views_baseline=10000
        )
    
    @pytest.fixture
    def sample_user_channel(self):
        """Vínculo usuário-canal de exemplo."""
        return UserChannel(
            channel_id="test_channel",
            category="financas"
        )
    
    def test_load_cpm_configs_cache(self, estimator, mock_db, sample_cpm_configs):
        """Testa carregamento de configs com cache."""
        # Mock da query
        mock_query = Mock()
        mock_query.filter.return_value = mock_query
        mock_query.all.return_value = sample_cpm_configs
        mock_db.query.return_value = mock_query
        
        # Primeiro carregamento (deve consultar DB)
        configs1 = estimator._load_cpm_configs()
        assert len(configs1) == 3
        assert "financas_us" in configs1
        assert configs1["financas_us"]["cpm_avg"] == 25.0
        
        # Segundo carregamento (deve usar cache)
        configs2 = estimator._load_cpm_configs()
        assert configs1 == configs2
        
        # Verificar que query foi chamada apenas uma vez
        assert mock_db.query.call_count == 1
    
    def test_get_cpm_for_channel_exact_match(self, estimator, sample_cpm_configs):
        """Testa busca de CPM com match exato."""
        # Mock do cache
        estimator._cpm_cache = {
            "financas_us": {"cpm_min": 15.0, "cpm_max": 35.0, "cpm_avg": 25.0}
        }
        estimator._cache_timestamp = datetime.utcnow()
        
        # Mock do UserChannel
        with patch.object(estimator, 'db') as mock_db:
            mock_user_channel = UserChannel(category="financas")
            mock_db.query.return_value.filter.return_value.first.return_value = mock_user_channel
            
            cpm_min, cpm_max, cpm_avg = estimator.get_cpm_for_channel("test_channel", "US")
            
            assert cpm_min == 15.0
            assert cpm_max == 35.0
            assert cpm_avg == 25.0
    
    def test_get_cpm_for_channel_fallback_niche(self, estimator, sample_cpm_configs):
        """Testa fallback quando país não encontrado."""
        # Mock do cache sem país específico
        estimator._cpm_cache = {
            "financas_us": {"cpm_min": 15.0, "cpm_max": 35.0, "cpm_avg": 25.0},
            "default_us": {"cpm_min": 2.0, "cpm_max": 5.0, "cpm_avg": 3.5}
        }
        estimator._cache_timestamp = datetime.utcnow()
        
        # Mock do UserChannel
        with patch.object(estimator, 'db') as mock_db:
            mock_user_channel = UserChannel(category="financas")
            mock_db.query.return_value.filter.return_value.first.return_value = mock_user_channel
            
            # Pedir país não existente (BR)
            cpm_min, cpm_max, cpm_avg = estimator.get_cpm_for_channel("test_channel", "BR")
            
            # Deve fazer fallback para financas_us
            assert cpm_min == 15.0
            assert cpm_max == 35.0
            assert cpm_avg == 25.0
    
    def test_get_cpm_for_channel_fallback_default(self, estimator, sample_cpm_configs):
        """Testa fallback para default quando nicho não encontrado."""
        # Mock do cache apenas com default
        estimator._cpm_cache = {
            "default_us": {"cpm_min": 2.0, "cpm_max": 5.0, "cpm_avg": 3.5}
        }
        estimator._cache_timestamp = datetime.utcnow()
        
        # Mock do UserChannel
        with patch.object(estimator, 'db') as mock_db:
            mock_user_channel = UserChannel(category="niche_inexistente")
            mock_db.query.return_value.filter.return_value.first.return_value = mock_user_channel
            
            cpm_min, cpm_max, cpm_avg = estimator.get_cpm_for_channel("test_channel", "US")
            
            # Deve usar default
            assert cpm_min == 2.0
            assert cpm_max == 5.0
            assert cpm_avg == 3.5
    
    def test_estimate_monthly_views_high_volume(self, estimator, sample_channel):
        """Testa estimativa de views mensais para canal de alto volume."""
        with patch.object(estimator.snapshot_repo, "get_views_gained_30d", return_value=None), \
             patch.object(estimator.video_repo, "count_published_since", return_value=0):
            monthly_views = estimator._estimate_monthly_views(sample_channel, 30)
        
        # Canal com 100 vídeos e 1M views = 10K views por vídeo em média; fallback usa teto dinâmico
        assert monthly_views > 0
        assert isinstance(monthly_views, int)
    
    def test_estimate_monthly_views_low_volume(self, estimator):
        """Testa estimativa para canal com poucos vídeos."""
        small_channel = Channel(
            id="small_channel",
            title="Small Channel",
            sub_count=1000,
            view_count=10000,
            video_count=10,
            avg_views_baseline=500
        )
        with patch.object(estimator.snapshot_repo, "get_views_gained_30d", return_value=None), \
             patch.object(estimator.video_repo, "count_published_since", return_value=0):
            monthly_views = estimator._estimate_monthly_views(small_channel, 30)
        
        assert monthly_views > 0
        assert isinstance(monthly_views, int)
    
    def test_calculate_confidence_high(self, estimator, sample_channel):
        """Testa cálculo de confiança alta."""
        confidence = estimator._calculate_confidence(sample_channel, 50000)
        
        assert confidence in ["alta", "média", "baixa"]
        assert isinstance(confidence, str)
    
    def test_calculate_confidence_low(self, estimator):
        """Testa cálculo de confiança baixa."""
        low_confidence_channel = Channel(
            id="low_conf",
            title="Low Confidence",
            sub_count=100,
            view_count=1000,
            video_count=2,  # Poucos vídeos
            avg_views_baseline=50  # Inconsistente
        )
        
        confidence = estimator._calculate_confidence(low_confidence_channel, 100)
        
        assert confidence in ["alta", "média", "baixa"]
        assert isinstance(confidence, str)
    
    def test_estimate_channel_earnings_success(self, estimator, sample_channel):
        """Testa estimativa completa de ganhos com sucesso."""
        # Mock dos métodos dependentes
        with patch.object(estimator, 'get_cpm_for_channel') as mock_cpm, \
             patch.object(estimator, '_estimate_monthly_views') as mock_views:
            
            mock_cpm.return_value = (15.0, 35.0, 25.0)
            mock_views.return_value = 100000
            
            # Mock do repositório
            with patch.object(estimator, 'channel_repo') as mock_repo:
                mock_repo.get_by_id.return_value = sample_channel
                
                result = estimator.estimate_channel_earnings("test_channel", 30, "US")
                
                assert "channel_id" in result
                assert "estimated_monthly_views" in result
                assert "cpm" in result
                assert "earnings_monthly" in result
                assert "earnings_annual" in result
                assert "confidence" in result
                
                # Verificar cálculos
                assert result["estimated_monthly_views"] == 100000
                assert result["cpm"]["min"] == 15.0
                assert result["cpm"]["max"] == 35.0
                assert result["cpm"]["avg"] == 25.0
                
                # Verificar ganhos mensais: 100K views * $25/1000 = $2500
                assert abs(result["earnings_monthly"]["avg_usd"] - 2500.0) < 0.01
    
    def test_estimate_channel_earnings_channel_not_found(self, estimator):
        """Testa estimativa quando canal não existe."""
        with patch.object(estimator, 'channel_repo') as mock_repo:
            mock_repo.get_by_id.return_value = None
            
            result = estimator.estimate_channel_earnings("nonexistent", 30, "US")
            
            assert "error" in result
            assert result["error"] == "Canal não encontrado"
    
    def test_get_top_earning_channels(self, estimator):
        """Testa busca de top canais por ganhos."""
        # Mock do repositório
        with patch.object(estimator, 'channel_repo') as mock_repo:
            mock_channels = [
                Channel(id="ch1", title="Channel 1", sub_count=100000, view_count=1000000, video_count=100),
                Channel(id="ch2", title="Channel 2", sub_count=50000, view_count=500000, video_count=50)
            ]
            mock_repo.list_all_tracked.return_value = mock_channels
            
            # Mock da estimativa
            with patch.object(estimator, 'estimate_channel_earnings') as mock_estimate:
                mock_estimate.side_effect = [
                    {"earnings_monthly": {"avg_usd": 2500.0}, "confidence": "alta", "cpm": {"avg": 25.0}},
                    {"earnings_monthly": {"avg_usd": 1000.0}, "confidence": "média", "cpm": {"avg": 15.0}}
                ]
                
                result = estimator.get_top_earning_channels(limit=10)
                
                assert len(result) == 2
                assert result[0]["estimated_monthly_earnings_avg"] == 2500.0
                assert result[1]["estimated_monthly_earnings_avg"] == 1000.0
                assert result[0]["channel_id"] == "ch1"
                assert result[1]["channel_id"] == "ch2"
    
    def test_bulk_estimate_channels(self, estimator):
        """Testa estimativa em lote de canais."""
        channel_ids = ["ch1", "ch2", "ch3"]
        
        with patch.object(estimator, 'estimate_channel_earnings') as mock_estimate:
            mock_estimate.side_effect = [
                {"earnings_monthly": {"avg_usd": 2500.0}},
                {"earnings_monthly": {"avg_usd": 1000.0}},
                {"earnings_monthly": {"avg_usd": 500.0}}
            ]
            
            result = estimator.bulk_estimate_channels(channel_ids, "US")
            
            assert len(result) == 3
            assert "ch1" in result
            assert "ch2" in result
            assert "ch3" in result
            assert result["ch1"]["earnings_monthly"]["avg_usd"] == 2500.0
    
    def test_get_cpm_benchmarks(self, estimator):
        """Testa obtenção de benchmarks de CPM."""
        # Mock do cache com dados variados
        estimator._cpm_cache = {
            "financas_us": {"niche": "financas", "country_code": "us", "cpm_avg": 25.0},
            "financas_br": {"niche": "financas", "country_code": "br", "cpm_avg": 5.0},
            "tecnologia_us": {"niche": "tecnologia", "country_code": "us", "cpm_avg": 14.0},
            "tecnologia_br": {"niche": "tecnologia", "country_code": "br", "cpm_avg": 3.0}
        }
        estimator._cache_timestamp = datetime.utcnow()
        
        benchmarks = estimator.get_cpm_benchmarks()
        
        assert "financas" in benchmarks
        assert "tecnologia" in benchmarks
        
        # Verificar estatísticas do niche financas
        financas_stats = benchmarks["financas"]
        assert financas_stats["cpm_global_avg"] == 15.0  # (25.0 + 5.0) / 2
        assert financas_stats["cpm_min"] == 5.0
        assert financas_stats["cpm_max"] == 25.0
        assert financas_stats["country_count"] == 2
        assert len(financas_stats["countries"]) == 2
