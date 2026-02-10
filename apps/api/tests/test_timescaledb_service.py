"""
Testes para TimescaleDBService.
"""
import pytest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime, timedelta
from sqlalchemy.orm import Session

from app.services.timescaledb_service import TimescaleDBService


class TestTimescaleDBService:
    """Testes para o serviço TimescaleDB."""
    
    @pytest.fixture
    def mock_db(self):
        """Mock do banco de dados."""
        return Mock(spec=Session)
    
    @pytest.fixture
    def service(self, mock_db):
        """Instância do serviço com DB mockado."""
        return TimescaleDBService(mock_db)
    
    @patch.dict('os.environ', {'ENABLE_TIMESCALEDB': 'false'})
    def test_initialization_disabled(self, mock_db):
        """Testa inicialização com TimescaleDB desabilitado."""
        service = TimescaleDBService(mock_db)
        
        assert service.enabled is False
    
    @patch.dict('os.environ', {'ENABLE_TIMESCALEDB': 'true'})
    def test_initialization_enabled(self, mock_db):
        """Testa inicialização com TimescaleDB habilitado."""
        # Mock da verificação de extensão
        mock_db.execute.return_value.scalar.return_value = True
        
        with patch.object(TimescaleDBService, '_create_hypertables'):
            service = TimescaleDBService(mock_db)
            
            assert service.enabled is True
    
    @patch.dict('os.environ', {'ENABLE_TIMESCALEDB': 'true'})
    def test_initialization_extension_not_found(self, mock_db):
        """Testa inicialização quando extensão não encontrada."""
        # Mock da verificação de extensão retornando False
        mock_db.execute.return_value.scalar.return_value = None
        
        service = TimescaleDBService(mock_db)
        
        assert service.enabled is False
    
    @patch.dict('os.environ', {'ENABLE_TIMESCALEDB': 'true'})
    def test_create_hypertables_success(self, mock_db):
        """Testa criação de hypertables com sucesso."""
        # Mock da verificação de extensão
        mock_db.execute.return_value.scalar.return_value = True
        
        service = TimescaleDBService(mock_db)
        service._create_hypertables()
        
        # Verificar se os comandos SQL foram executados
        assert mock_db.execute.called
        assert mock_db.commit.called
    
    @patch.dict('os.environ', {'ENABLE_TIMESCALEDB': 'true'})
    def test_create_hypertables_error(self, mock_db):
        """Testa tratamento de erro na criação de hypertables."""
        # Mock da verificação de extensão
        mock_db.execute.return_value.scalar.return_value = True
        mock_db.execute.side_effect = Exception("SQL Error")
        
        service = TimescaleDBService(mock_db)
        
        # Não deve lançar exceção
        service._create_hypertables()
        
        # Deve ter feito rollback
        mock_db.rollback.assert_called()
    
    @patch.dict('os.environ', {'ENABLE_TIMESCALEDB': 'true'})
    def test_create_continuous_aggregates_success(self, mock_db):
        """Testa criação de continuous aggregates com sucesso."""
        # Mock da verificação de extensão
        mock_db.execute.return_value.scalar.return_value = True
        
        service = TimescaleDBService(mock_db)
        result = service.create_continuous_aggregates()
        
        assert result is True
        assert mock_db.execute.called
        assert mock_db.commit.called
    
    @patch.dict('os.environ', {'ENABLE_TIMESCALEDB': 'false'})
    def test_create_continuous_aggregates_disabled(self, mock_db):
        """Testa criação de aggregates quando desabilitado."""
        service = TimescaleDBService(mock_db)
        result = service.create_continuous_aggregates()
        
        assert result is False
        assert not mock_db.execute.called
    
    def test_get_time_series_data_disabled(self, mock_db):
        """Testa busca de dados quando TimescaleDB desabilitado."""
        service = TimescaleDBService(mock_db)
        
        result = service.get_time_series_data(
            'metrics_history',
            'collected_at',
            {'video_id': 'vid1'},
            (datetime.utcnow() - timedelta(days=30), datetime.utcnow())
        )
        
        # Deve usar query padrão
        assert isinstance(result, list)
    
    @patch.dict('os.environ', {'ENABLE_TIMESCALEDB': 'true'})
    def test_get_time_series_data_with_aggregation(self, mock_db):
        """Testa busca de dados com agregação."""
        # Mock da verificação de extensão
        mock_db.execute.return_value.scalar.return_value = True
        
        service = TimescaleDBService(mock_db)
        
        # Mock do resultado
        mock_result = [
            {'time_bucket': datetime.utcnow(), 'aggregated_views': 1000, 'data_points': 10}
        ]
        mock_db.execute.return_value = mock_result
        
        result = service.get_time_series_data(
            'metrics_history',
            'collected_at',
            {'video_id': 'vid1'},
            (datetime.utcnow() - timedelta(days=30), datetime.utcnow()),
            aggregation='SUM',
            interval='1 day'
        )
        
        assert len(result) == 1
        assert result[0]['aggregated_views'] == 1000
        assert result[0]['data_points'] == 10
    
    @patch.dict('os.environ', {'ENABLE_TIMESCALEDB': 'true'})
    def test_get_time_series_data_fallback_on_error(self, mock_db):
        """Testa fallback para query padrão em caso de erro."""
        # Mock da verificação de extensão
        mock_db.execute.return_value.scalar.return_value = True
        mock_db.execute.side_effect = [Exception("TimescaleDB error"), None]
        
        service = TimescaleDBService(mock_db)
        
        result = service.get_time_series_data(
            'metrics_history',
            'collected_at',
            {'video_id': 'vid1'},
            (datetime.utcnow() - timedelta(days=30), datetime.utcnow())
        )
        
        # Deve fazer fallback para query padrão
        assert isinstance(result, list)
    
    @patch.dict('os.environ', {'ENABLE_TIMESCALEDB': 'true'})
    def test_get_video_performance_analysis_with_continuous_aggregate(self, mock_db):
        """Testa análise de performance usando continuous aggregate."""
        # Mock da verificação de extensão
        mock_db.execute.return_value.scalar.return_value = True
        
        service = TimescaleDBService(mock_db)
        
        # Mock do resultado do continuous aggregate
        mock_result = [
            {
                'day': datetime.utcnow() - timedelta(days=1),
                'total_views': 1000,
                'data_points': 24,
                'prev_views': 800,
                'daily_growth': 200
            },
            {
                'day': datetime.utcnow(),
                'total_views': 1200,
                'data_points': 24,
                'prev_views': 1000,
                'daily_growth': 200
            }
        ]
        mock_db.execute.return_value = mock_result
        
        result = service.get_video_performance_analysis('vid1', 30)
        
        assert result['video_id'] == 'vid1'
        assert result['period_days'] == 30
        assert result['data_points'] == 2
        assert result['total_growth'] == 200  # 1200 - 1000
        assert result['avg_daily_growth'] == 200.0
        assert result['max_daily_growth'] == 200
        assert 'data' in result
    
    @patch.dict('os.environ', {'ENABLE_TIMESCALEDB': 'true'})
    def test_get_video_performance_analysis_fallback_to_standard(self, mock_db):
        """Testa fallback para query padrão em análise de vídeo."""
        # Mock da verificação de extensão
        mock_db.execute.return_value.scalar.return_value = True
        
        # Mock que falha na primeira chamada (continuous aggregate)
        mock_db.execute.side_effect = [
            Exception("Continuous aggregate not available"),  # Primeira chamada falha
            None  # Segunda chamada (query padrão) succeed
        ]
        
        service = TimescaleDBService(mock_db)
        
        # Mock do resultado da query padrão
        standard_result = [
            {
                'video_id': 'vid1',
                'view_count': 1000,
                'collected_at': datetime.utcnow() - timedelta(days=1)
            },
            {
                'video_id': 'vid1',
                'view_count': 1200,
                'collected_at': datetime.utcnow()
            }
        ]
        
        # Configurar o mock para retornar dados na segunda chamada
        def mock_execute(query, params=None):
            if "video_daily_stats" in str(query):
                raise Exception("Continuous aggregate not available")
            else:
                return standard_result
        
        mock_db.execute.side_effect = mock_execute
        
        result = service.get_video_performance_analysis('vid1', 30)
        
        assert result['video_id'] == 'vid1'
        assert 'total_growth' in result
        assert 'avg_daily_growth' in result
    
    def test_get_video_performance_analysis_no_data(self, mock_db):
        """Testa análise de vídeo sem dados."""
        service = TimescaleDBService(mock_db)
        
        # Mock retornando lista vazia
        mock_db.execute.return_value = []
        
        result = service.get_video_performance_analysis('vid1', 30)
        
        assert 'error' in result
        assert result['error'] == 'Dados não encontrados'
    
    @patch.dict('os.environ', {'ENABLE_TIMESCALEDB': 'true'})
    def test_get_channel_growth_trends_with_weekly_aggregate(self, mock_db):
        """Testa análise de tendências usando aggregate semanal."""
        # Mock da verificação de extensão
        mock_db.execute.return_value.scalar.return_value = True
        
        service = TimescaleDBService(mock_db)
        
        # Mock do resultado do continuous aggregate semanal
        mock_result = [
            {
                'week': datetime.utcnow() - timedelta(weeks=1),
                'total_subs': 95000,
                'total_views': 950000,
                'prev_subs': 90000,
                'weekly_sub_growth': 5000,
                'weekly_view_growth': 50000
            },
            {
                'week': datetime.utcnow(),
                'total_subs': 100000,
                'total_views': 1000000,
                'prev_subs': 95000,
                'weekly_sub_growth': 5000,
                'weekly_view_growth': 50000
            }
        ]
        mock_db.execute.return_value = mock_result
        
        result = service.get_channel_growth_trends('ch1', 6)
        
        assert result['channel_id'] == 'ch1'
        assert result['period_months'] == 6
        assert result['data_points'] == 2
        assert result['total_sub_growth'] == 10000  # 5000 + 5000
        assert result['total_view_growth'] == 100000  # 50000 + 50000
        assert result['avg_weekly_sub_growth'] == 5000.0
        assert result['avg_weekly_view_growth'] == 50000.0
        assert result['max_weekly_sub_growth'] == 5000
        assert result['max_weekly_view_growth'] == 50000
    
    def test_get_channel_growth_trends_no_data(self, mock_db):
        """Testa análise de tendências sem dados."""
        service = TimescaleDBService(mock_db)
        
        # Mock retornando lista vazia
        mock_db.execute.return_value = []
        
        result = service.get_channel_growth_trends('ch1', 6)
        
        assert 'error' in result
        assert result['error'] == 'Dados não encontrados'
    
    def test_get_database_info_enabled(self, mock_db):
        """Testa obtenção de informações do banco com TimescaleDB."""
        # Mock das respostas do banco
        mock_result1 = Mock()
        mock_result1.scalar.return_value = "PostgreSQL 15.0"
        
        mock_result2 = Mock()
        mock_result2.scalar.return_value = "2.12.0"
        
        mock_result3 = Mock()
        mock_result3.__iter__ = Mock(return_value=iter([]))
        
        mock_result4 = Mock()
        mock_result4.__iter__ = Mock(return_value=iter([]))
        
        mock_db.execute.side_effect = [
            mock_result1,  # Versão PG
            mock_result2,  # Versão TimescaleDB
            mock_result3,  # Hypertables
            mock_result4   # Continuous aggregates
        ]
        
        with patch.dict('os.environ', {'ENABLE_TIMESCALEDB': 'true'}):
            service = TimescaleDBService(mock_db)
            service.enabled = True  # Forçar enabled para teste
            
            result = service.get_database_info()
            
            assert 'postgresql_version' in result
            assert 'timescaledb_enabled' in result
            assert result['timescaledb_enabled'] is True
            assert 'timescaledb_version' in result
            assert 'hypertables' in result
            assert 'continuous_aggregates' in result
    
    def test_get_database_info_disabled(self, mock_db):
        """Testa obtenção de informações com TimescaleDB desabilitado."""
        service = TimescaleDBService(mock_db)
        service.enabled = False
        
        # Mock da versão PostgreSQL
        mock_db.execute.return_value.scalar.return_value = "PostgreSQL 15.0"
        
        result = service.get_database_info()
        
        assert 'postgresql_version' in result
        assert result['timescaledb_enabled'] is False
        assert result['timescaledb_version'] is None
    
    def test_get_database_info_error(self, mock_db):
        """Testa tratamento de erro ao obter informações do banco."""
        mock_db.execute.side_effect = Exception("Database error")
        
        service = TimescaleDBService(mock_db)
        
        result = service.get_database_info()
        
        assert 'error' in result
        assert result['error'] == 'Database error'
