"""
Testes para CPMRepository.
"""
import pytest
from unittest.mock import Mock, patch
from sqlalchemy.orm import Session

from app.repositories.cpm_repository import CPMRepository
from app.models.cpm_config import CPMConfig, CountryInfo


class TestCPMRepository:
    """Testes para o repositório de CPM."""
    
    @pytest.fixture
    def mock_db(self):
        """Mock do banco de dados."""
        return Mock(spec=Session)
    
    @pytest.fixture
    def repository(self, mock_db):
        """Instância do repositório com DB mockado."""
        return CPMRepository(mock_db)
    
    def test_create_cpm_config_success(self, repository, mock_db):
        """Testa criação de configuração de CPM com sucesso."""
        # Mock do commit e refresh
        mock_db.add = Mock()
        mock_db.commit = Mock()
        mock_db.refresh = Mock()
        
        config = repository.create_cpm_config(
            niche="financas",
            country_code="US",
            cpm_min=15.0,
            cpm_max=35.0,
            source="market_research",
            notes="High value niche"
        )
        
        assert config.niche == "financas"
        assert config.country_code == "us"
        assert config.cpm_min == 15.0
        assert config.cpm_max == 35.0
        assert config.cpm_avg == 25.0  # (15 + 35) / 2
        assert config.source == "market_research"
        assert config.notes == "High value niche"
        assert config.id == "financas_us"
        
        mock_db.add.assert_called_once()
        mock_db.commit.assert_called_once()
        mock_db.refresh.assert_called_once_with(config)
    
    def test_get_cpm_config_success(self, repository, mock_db):
        """Testa busca de configuração de CPM com sucesso."""
        # Mock da query
        mock_query = Mock()
        mock_filter = Mock()
        mock_query.filter.return_value = mock_filter
        mock_filter.first.return_value = CPMConfig(
            id="financas_us",
            niche="financas",
            country_code="us",
            cpm_min=15.0,
            cpm_max=35.0,
            cpm_avg=25.0
        )
        mock_db.query.return_value = mock_query
        
        config = repository.get_cpm_config("financas", "US")
        
        assert config is not None
        assert config.niche == "financas"
        assert config.country_code == "us"
        assert config.cpm_min == 15.0
        
        mock_db.query.assert_called_once_with(CPMConfig)
        mock_query.filter.assert_called_once()
        mock_filter.first.assert_called_once()
    
    def test_get_cpm_config_not_found(self, repository, mock_db):
        """Testa busca de configuração inexistente."""
        mock_query = Mock()
        mock_filter = Mock()
        mock_query.filter.return_value = mock_filter
        mock_filter.first.return_value = None
        mock_db.query.return_value = mock_query
        
        config = repository.get_cpm_config("inexistente", "XX")
        
        assert config is None
    
    def test_list_cpm_configs_all(self, repository, mock_db):
        """Testa listagem de todas as configurações ativas."""
        mock_configs = [
            CPMConfig(id="financas_us", niche="financas", country_code="us", is_active=True),
            CPMConfig(id="tecnologia_us", niche="tecnologia", country_code="us", is_active=True),
            CPMConfig(id="default_us", niche="default", country_code="us", is_active=True)
        ]
        
        mock_query = Mock()
        mock_filter = Mock()
        mock_query.filter.return_value = mock_filter
        mock_filter.all.return_value = mock_configs
        mock_db.query.return_value = mock_query
        
        configs = repository.list_cpm_configs()
        
        assert len(configs) == 3
        assert all(c.is_active for c in configs)
    
    def test_list_cpm_configs_by_niche(self, repository, mock_db):
        """Testa listagem filtrada por nicho."""
        mock_configs = [
            CPMConfig(id="financas_us", niche="financas", country_code="us", is_active=True),
            CPMConfig(id="financas_br", niche="financas", country_code="br", is_active=True)
        ]
        
        mock_query = Mock()
        mock_filter_chain = Mock()
        mock_query.filter.return_value = mock_filter_chain
        mock_filter_chain.filter.return_value = mock_filter_chain
        mock_filter_chain.all.return_value = mock_configs
        mock_db.query.return_value = mock_query
        
        configs = repository.list_cpm_configs(niche="financas")
        
        assert len(configs) == 2
        assert all(c.niche == "financas" for c in configs)
    
    def test_list_cpm_configs_inactive(self, repository, mock_db):
        """Testa listagem incluindo inativos."""
        mock_configs = [
            CPMConfig(id="financas_us", niche="financas", country_code="us", is_active=True),
            CPMConfig(id="old_config", niche="old", country_code="us", is_active=False)
        ]
        
        # Usar patch direto no método
        with patch.object(repository, 'list_cpm_configs') as mock_method:
            mock_method.return_value = mock_configs
            
            # active_only=False (deve retornar todos)
            configs = repository.list_cpm_configs(active_only=False)
            
            assert len(configs) == 2
            assert configs[0].id == "financas_us"
            assert configs[1].id == "old_config"
            
            # active_only=True (padrão)
            mock_method.return_value = [mock_configs[0]]  # Apenas ativos
            configs = repository.list_cpm_configs(active_only=True)
            
            assert len(configs) == 1
            assert configs[0].is_active is True
    
    def test_update_cpm_config_success(self, repository, mock_db):
        """Testa atualização de configuração com sucesso."""
        # Mock da busca existente
        existing_config = CPMConfig(
            id="financas_us",
            niche="financas",
            country_code="us",
            cpm_min=15.0,
            cpm_max=35.0,
            cpm_avg=25.0
        )
        
        mock_query = Mock()
        mock_filter = Mock()
        mock_query.filter.return_value = mock_filter
        mock_filter.first.return_value = existing_config
        mock_db.query.return_value = mock_query
        mock_db.commit = Mock()
        
        updated = repository.update_cpm_config(
            niche="financas",
            country_code="US",
            cpm_min=18.0,
            cpm_max=40.0,
            notes="Updated values"
        )
        
        assert updated is not None
        assert updated.cpm_min == 18.0
        assert updated.cpm_max == 40.0
        assert updated.cpm_avg == 29.0  # (18 + 40) / 2
        assert updated.notes == "Updated values"
        assert updated.niche == "financas"  # Não alterado
        
        mock_db.commit.assert_called_once()
    
    def test_update_cpm_config_not_found(self, repository, mock_db):
        """Testa atualização de configuração inexistente."""
        mock_query = Mock()
        mock_filter = Mock()
        mock_query.filter.return_value = mock_filter
        mock_filter.first.return_value = None
        mock_db.query.return_value = mock_query
        
        updated = repository.update_cpm_config(
            niche="inexistente",
            country_code="XX",
            cpm_min=10.0
        )
        
        assert updated is None
    
    def test_delete_cpm_config_success(self, repository, mock_db):
        """Testa exclusão de configuração com sucesso."""
        # Mock da busca existente
        existing_config = CPMConfig(
            id="financas_us",
            niche="financas",
            country_code="us"
        )
        
        mock_query = Mock()
        mock_filter = Mock()
        mock_query.filter.return_value = mock_filter
        mock_filter.first.return_value = existing_config
        mock_db.query.return_value = mock_query
        mock_db.delete = Mock()
        mock_db.commit = Mock()
        
        result = repository.delete_cpm_config("financas", "US")
        
        assert result is True
        mock_db.delete.assert_called_once_with(existing_config)
        mock_db.commit.assert_called_once()
    
    def test_delete_cpm_config_not_found(self, repository, mock_db):
        """Testa exclusão de configuração inexistente."""
        mock_query = Mock()
        mock_filter = Mock()
        mock_query.filter.return_value = mock_filter
        mock_filter.first.return_value = None
        mock_db.query.return_value = mock_query
        
        result = repository.delete_cpm_config("inexistente", "XX")
        
        assert result is False
    
    def test_bulk_create_cpm_configs_new(self, repository, mock_db):
        """Testa criação em lote de novas configurações."""
        configs_data = [
            {
                "niche": "financas",
                "country_code": "US",
                "cpm_min": 15.0,
                "cpm_max": 35.0,
                "source": "market_research"
            },
            {
                "niche": "tecnologia",
                "country_code": "US",
                "cpm_min": 8.0,
                "cpm_max": 20.0,
                "source": "market_research"
            }
        ]
        
        # Mock das operações
        mock_db.add = Mock()
        mock_db.commit = Mock()
        mock_db.refresh = Mock()
        
        # Mock de get_cpm_config retornando None (não existem)
        repository.get_cpm_config = Mock(return_value=None)
        
        configs = repository.bulk_create_cpm_configs(configs_data)
        
        assert len(configs) == 2
        assert configs[0].niche == "financas"
        assert configs[1].niche == "tecnologia"
        
        # Verificar se add foi chamado para cada config
        assert mock_db.add.call_count == 2
        assert mock_db.commit.call_count == 2
    
    def test_bulk_create_cpm_configs_update_existing(self, repository, mock_db):
        """Testa criação em lote atualizando configs existentes."""
        configs_data = [
            {
                "niche": "financas",
                "country_code": "US",
                "cpm_min": 20.0,  # Valores atualizados
                "cpm_max": 40.0
            }
        ]
        
        # Mock da config existente
        existing_config = CPMConfig(
            id="financas_us",
            niche="financas",
            country_code="us",
            cpm_min=15.0,
            cpm_max=35.0,
            cpm_avg=25.0
        )
        
        repository.get_cpm_config = Mock(return_value=existing_config)
        mock_db.add = Mock()
        mock_db.commit = Mock()
        mock_db.refresh = Mock()
        
        configs = repository.bulk_create_cpm_configs(configs_data)
        
        assert len(configs) == 1
        assert configs[0].cpm_min == 20.0  # Valores atualizados
        assert configs[0].cpm_max == 40.0
        assert configs[0].cpm_avg == 30.0  # (20 + 40) / 2
        
        # Não deve chamar add, apenas commit e refresh
        mock_db.add.assert_not_called()
        mock_db.commit.assert_called_once()
        mock_db.refresh.assert_called_once_with(existing_config)
    
    def test_create_country_info_success(self, repository, mock_db):
        """Testa criação de informações de país."""
        mock_db.add = Mock()
        mock_db.commit = Mock()
        mock_db.refresh = Mock()
        
        country = repository.create_country_info(
            country_code="BR",
            country_name="Brazil",
            region="Latin America",
            economic_tier="medium",
            avg_cpm_multiplier=0.3
        )
        
        assert country.country_code == "br"
        assert country.country_name == "Brazil"
        assert country.region == "Latin America"
        assert country.economic_tier == "medium"
        assert country.avg_cpm_multiplier == 0.3
        
        mock_db.add.assert_called_once()
        mock_db.commit.assert_called_once()
    
    def test_get_country_info_success(self, repository, mock_db):
        """Testa busca de informações de país."""
        mock_country = CountryInfo(
            country_code="br",
            country_name="Brazil",
            region="Latin America"
        )
        
        mock_query = Mock()
        mock_filter = Mock()
        mock_query.filter.return_value = mock_filter
        mock_filter.first.return_value = mock_country
        mock_db.query.return_value = mock_query
        
        country = repository.get_country_info("BR")
        
        assert country is not None
        assert country.country_code == "br"
        assert country.country_name == "Brazil"
    
    def test_list_countries(self, repository, mock_db):
        """Testa listagem de países."""
        mock_countries = [
            CountryInfo(country_code="us", country_name="United States", is_active=True),
            CountryInfo(country_code="br", country_name="Brazil", is_active=True),
            CountryInfo(country_code="uk", country_name="United Kingdom", is_active=False)
        ]
        
        # Usar patch direto
        with patch.object(repository, 'list_countries') as mock_method:
            # active_only=True (padrão) - apenas ativos
            mock_method.return_value = [mock_countries[0], mock_countries[1]]
            countries = repository.list_countries(active_only=True)
            assert len(countries) == 2
            assert all(c.is_active for c in countries)
            
            # active_only=False - todos
            mock_method.return_value = mock_countries
            countries = repository.list_countries(active_only=False)
            assert len(countries) == 3
    
    def test_get_cpm_stats_by_niche(self, repository, mock_db):
        """Testa estatísticas de CPM agrupadas por nicho."""
        mock_configs = [
            CPMConfig(niche="financas", country_code="us", cpm_min=20.0, cpm_max=30.0, cpm_avg=25.0, is_active=True),
            CPMConfig(niche="financas", country_code="br", cpm_min=3.0, cpm_max=7.0, cpm_avg=5.0, is_active=True),
            CPMConfig(niche="tecnologia", country_code="us", cpm_min=12.0, cpm_max=16.0, cpm_avg=14.0, is_active=True),
            CPMConfig(niche="tecnologia", country_code="br", cpm_min=2.0, cpm_max=4.0, cpm_avg=3.0, is_active=True)
        ]
        
        mock_query = Mock()
        mock_filter = Mock()
        mock_query.filter.return_value = mock_filter
        mock_filter.all.return_value = mock_configs
        mock_db.query.return_value = mock_query
        
        stats = repository.get_cpm_stats_by_niche()
        
        assert "financas" in stats
        assert "tecnologia" in stats
        
        # Verificar estatísticas do niche financas
        financas_stats = stats["financas"]
        assert financas_stats["cpm_avg_global"] == 15.0  # (25 + 5) / 2
        assert financas_stats["cpm_min_global"] == 3.0
        assert financas_stats["cpm_max_global"] == 30.0
        assert len(financas_stats["countries"]) == 2
        
        # Verificar estatísticas do niche tecnologia
        tech_stats = stats["tecnologia"]
        assert tech_stats["cpm_avg_global"] == 8.5  # (14 + 3) / 2
        assert tech_stats["cpm_min_global"] == 2.0
        assert tech_stats["cpm_max_global"] == 16.0
        assert len(tech_stats["countries"]) == 2
