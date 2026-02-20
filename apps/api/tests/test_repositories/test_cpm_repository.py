"""Testes para CPMRepository."""
import pytest

from app.repositories.cpm_repository import CPMRepository
from app.models.cpm_config import CPMConfig, CountryInfo


class TestCPMRepository:
    """Testes para CPMRepository."""
    
    def test_create_cpm_config_success(self, db_session):
        """Testa criação de configuração CPM."""
        repo = CPMRepository(db_session)
        
        result = repo.create_cpm_config(
            niche="Tech",
            country_code="BR",
            cpm_min=10.0,
            cpm_max=20.0,
            source="test",
            notes="Test config"
        )
        
        assert result.id is not None
        assert result.niche == "tech"
        assert result.country_code == "br"
        assert result.cpm_avg == 15.0
    
    def test_get_cpm_config_success(self, db_session):
        """Testa obtenção de configuração CPM."""
        repo = CPMRepository(db_session)
        repo.create_cpm_config("Tech", "BR", 10.0, 20.0)
        
        result = repo.get_cpm_config("Tech", "BR")
        
        assert result is not None
        assert result.niche == "tech"
        assert result.country_code == "br"
    
    def test_get_cpm_config_not_found(self, db_session):
        """Testa obtenção de configuração inexistente."""
        repo = CPMRepository(db_session)
        result = repo.get_cpm_config("NonExistent", "XX")
        
        assert result is None
    
    def test_list_cpm_configs_by_niche(self, db_session):
        """Testa listagem de CPMs por niche."""
        repo = CPMRepository(db_session)
        repo.create_cpm_config("Tech", "BR", 10.0, 20.0)
        repo.create_cpm_config("Tech", "US", 15.0, 25.0)
        repo.create_cpm_config("Gaming", "BR", 12.0, 22.0)
        
        results = repo.list_cpm_configs(niche="Tech")
        
        assert len(results) == 2
        assert all(cpm.niche == "tech" for cpm in results)
    
    def test_list_cpm_configs_by_country(self, db_session):
        """Testa listagem de CPMs por país."""
        repo = CPMRepository(db_session)
        repo.create_cpm_config("Tech", "BR", 10.0, 20.0)
        repo.create_cpm_config("Gaming", "BR", 12.0, 22.0)
        repo.create_cpm_config("Tech", "US", 15.0, 25.0)
        
        results = repo.list_cpm_configs(country_code="BR")
        
        assert len(results) == 2
        assert all(cpm.country_code == "br" for cpm in results)
    
    def test_update_cpm_config_success(self, db_session):
        """Testa atualização de configuração CPM."""
        repo = CPMRepository(db_session)
        repo.create_cpm_config("Tech", "BR", 10.0, 20.0)
        
        result = repo.update_cpm_config("Tech", "BR", cpm_min=12.0, cpm_max=22.0)
        
        assert result is not None
        assert result.cpm_min == 12.0
        assert result.cpm_max == 22.0
        assert result.cpm_avg == 17.0
    
    def test_update_cpm_config_not_found(self, db_session):
        """Testa atualização de configuração inexistente."""
        repo = CPMRepository(db_session)
        result = repo.update_cpm_config("NonExistent", "XX", cpm_min=10.0)
        
        assert result is None
    
    def test_delete_cpm_config_success(self, db_session):
        """Testa exclusão de configuração CPM."""
        repo = CPMRepository(db_session)
        repo.create_cpm_config("Tech", "BR", 10.0, 20.0)
        
        success = repo.delete_cpm_config("Tech", "BR")
        
        assert success is True
        result = repo.get_cpm_config("Tech", "BR")
        assert result is None
    
    def test_delete_cpm_config_not_found(self, db_session):
        """Testa exclusão de configuração inexistente."""
        repo = CPMRepository(db_session)
        success = repo.delete_cpm_config("NonExistent", "XX")
        
        assert success is False
    
    def test_bulk_create_cpm_configs(self, db_session):
        """Testa criação em lote de configurações CPM."""
        repo = CPMRepository(db_session)
        
        configs_data = [
            {"niche": "Tech", "country_code": "BR", "cpm_min": 10.0, "cpm_max": 20.0},
            {"niche": "Gaming", "country_code": "US", "cpm_min": 12.0, "cpm_max": 22.0}
        ]
        
        results = repo.bulk_create_cpm_configs(configs_data)
        
        assert len(results) == 2
    
    def test_create_country_info_success(self, db_session):
        """Testa criação de informações de país."""
        repo = CPMRepository(db_session)
        
        result = repo.create_country_info(
            country_code="BR",
            country_name="Brazil",
            region="South America",
            economic_tier="Emerging",
            avg_cpm_multiplier=1.2
        )
        
        assert result.country_code == "br"
        assert result.country_name == "Brazil"
    
    def test_get_country_info_success(self, db_session):
        """Testa obtenção de informações de país."""
        repo = CPMRepository(db_session)
        repo.create_country_info("BR", "Brazil")
        
        result = repo.get_country_info("BR")
        
        assert result is not None
        assert result.country_name == "Brazil"
    
    def test_list_countries_success(self, db_session):
        """Testa listagem de países."""
        repo = CPMRepository(db_session)
        repo.create_country_info("BR", "Brazil")
        repo.create_country_info("US", "United States")
        
        results = repo.list_countries()
        
        assert len(results) >= 2
    
    def test_get_cpm_stats_by_niche(self, db_session):
        """Testa obtenção de estatísticas de CPM por niche."""
        repo = CPMRepository(db_session)
        repo.create_cpm_config("Tech", "BR", 10.0, 20.0)
        repo.create_cpm_config("Tech", "US", 15.0, 25.0)
        repo.create_cpm_config("Gaming", "BR", 12.0, 22.0)
        
        stats = repo.get_cpm_stats_by_niche()
        
        assert "tech" in stats
        assert "gaming" in stats
        assert "cpm_avg_global" in stats["tech"]
