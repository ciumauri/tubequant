"""
Repositório para gerenciamento de configurações de CPM.
"""
from typing import List, Optional, Dict
from sqlalchemy.orm import Session
from sqlalchemy import and_

from app.models.cpm_config import CPMConfig, CountryInfo


class CPMRepository:
    """Repositório para configurações de CPM e informações de países."""
    
    def __init__(self, db: Session):
        self.db = db

    def create_cpm_config(
        self,
        niche: str,
        country_code: str,
        cpm_min: float,
        cpm_max: float,
        source: Optional[str] = None,
        notes: Optional[str] = None
    ) -> CPMConfig:
        """Cria uma nova configuração de CPM."""
        cpm_avg = (cpm_min + cpm_max) / 2
        config_id = f"{niche.lower()}_{country_code.lower()}"
        
        config = CPMConfig(
            id=config_id,
            niche=niche.lower(),
            country_code=country_code.lower(),
            cpm_min=cpm_min,
            cpm_max=cpm_max,
            cpm_avg=cpm_avg,
            source=source,
            notes=notes
        )
        
        self.db.add(config)
        self.db.commit()
        self.db.refresh(config)
        
        return config

    def get_cpm_config(self, niche: str, country_code: str) -> Optional[CPMConfig]:
        """Busca configuração de CPM específica."""
        config_id = f"{niche.lower()}_{country_code.lower()}"
        return self.db.query(CPMConfig).filter(CPMConfig.id == config_id).first()

    def list_cpm_configs(
        self,
        niche: Optional[str] = None,
        country_code: Optional[str] = None,
        active_only: bool = True
    ) -> List[CPMConfig]:
        """Lista configurações de CPM com filtros."""
        query = self.db.query(CPMConfig)
        
        if niche:
            query = query.filter(CPMConfig.niche == niche.lower())
        if country_code:
            query = query.filter(CPMConfig.country_code == country_code.lower())
        if active_only:
            query = query.filter(CPMConfig.is_active == True)
        
        return query.all()

    def update_cpm_config(
        self,
        niche: str,
        country_code: str,
        cpm_min: Optional[float] = None,
        cpm_max: Optional[float] = None,
        source: Optional[str] = None,
        notes: Optional[str] = None,
        is_active: Optional[bool] = None
    ) -> Optional[CPMConfig]:
        """Atualiza configuração de CPM existente."""
        config = self.get_cpm_config(niche, country_code)
        if not config:
            return None
        
        if cpm_min is not None:
            config.cpm_min = cpm_min
        if cpm_max is not None:
            config.cpm_max = cpm_max
        if cpm_min is not None or cpm_max is not None:
            config.cpm_avg = (config.cpm_min + config.cpm_max) / 2
        if source is not None:
            config.source = source
        if notes is not None:
            config.notes = notes
        if is_active is not None:
            config.is_active = is_active
        
        self.db.commit()
        self.db.refresh(config)
        
        return config

    def delete_cpm_config(self, niche: str, country_code: str) -> bool:
        """Remove configuração de CPM."""
        config = self.get_cpm_config(niche, country_code)
        if not config:
            return False
        
        self.db.delete(config)
        self.db.commit()
        return True

    def bulk_create_cpm_configs(self, configs_data: List[Dict]) -> List[CPMConfig]:
        """Cria múltiplas configurações de CPM em lote."""
        configs = []
        has_updates = False
        
        for data in configs_data:
            niche = data.get("niche", "").lower()
            country_code = data.get("country_code", "").lower()
            cpm_min = data.get("cpm_min")
            cpm_max = data.get("cpm_max")
            source = data.get("source")
            notes = data.get("notes")
            
            if not niche or not country_code or cpm_min is None or cpm_max is None:
                continue
            
            # Verificar se já existe
            existing = self.get_cpm_config(niche, country_code)
            if existing:
                # Atualizar existente
                existing.cpm_min = cpm_min
                existing.cpm_max = cpm_max
                existing.cpm_avg = (cpm_min + cpm_max) / 2
                if source:
                    existing.source = source
                if notes:
                    existing.notes = notes
                configs.append(existing)
                has_updates = True
            else:
                # Criar novo
                config = self.create_cpm_config(niche, country_code, cpm_min, cpm_max, source, notes)
                configs.append(config)
        
        # Fazer commit se houver atualizações (novos configs já fazem commit no create_cpm_config)
        if has_updates:
            self.db.commit()
            # Refresh nos configs atualizados
            for config in configs:
                if config in [c for c in configs if hasattr(c, '_sa_instance_state')]:
                    self.db.refresh(config)
        
        return configs

    # Métodos para CountryInfo
    def create_country_info(
        self,
        country_code: str,
        country_name: str,
        region: Optional[str] = None,
        economic_tier: Optional[str] = None,
        avg_cpm_multiplier: float = 1.0
    ) -> CountryInfo:
        """Cria informações de país."""
        country = CountryInfo(
            country_code=country_code.lower(),
            country_name=country_name,
            region=region,
            economic_tier=economic_tier,
            avg_cpm_multiplier=avg_cpm_multiplier
        )
        
        self.db.add(country)
        self.db.commit()
        self.db.refresh(country)
        
        return country

    def get_country_info(self, country_code: str) -> Optional[CountryInfo]:
        """Busca informações de país."""
        return self.db.query(CountryInfo).filter(
            CountryInfo.country_code == country_code.lower()
        ).first()

    def list_countries(self, active_only: bool = True) -> List[CountryInfo]:
        """Lista todos os países."""
        query = self.db.query(CountryInfo)
        if active_only:
            query = query.filter(CountryInfo.is_active == True)
        
        return query.order_by(CountryInfo.country_name).all()

    def get_cpm_stats_by_niche(self) -> Dict[str, Dict]:
        """Retorna estatísticas de CPM agrupadas por nicho."""
        configs = self.list_cpm_configs(active_only=True)
        
        stats = {}
        for config in configs:
            niche = config.niche
            
            if niche not in stats:
                stats[niche] = {
                    "countries": [],
                    "cpm_values": [],
                    "cpm_min_global": float('inf'),
                    "cpm_max_global": 0,
                    "cpm_avg_global": 0
                }
            
            stats[niche]["countries"].append({
                "country_code": config.country_code,
                "cpm_min": config.cpm_min,
                "cpm_max": config.cpm_max,
                "cpm_avg": config.cpm_avg
            })
            
            stats[niche]["cpm_values"].append(config.cpm_avg)
            stats[niche]["cpm_min_global"] = min(stats[niche]["cpm_min_global"], config.cpm_min)
            stats[niche]["cpm_max_global"] = max(stats[niche]["cpm_max_global"], config.cpm_max)
        
        # Calcular médias globais
        for niche in stats:
            values = stats[niche]["cpm_values"]
            if values:
                stats[niche]["cpm_avg_global"] = sum(values) / len(values)
            else:
                stats[niche]["cpm_avg_global"] = 0
            
            # Remover lista temporária
            del stats[niche]["cpm_values"]
            
            # Corrigir infinito
            if stats[niche]["cpm_min_global"] == float('inf'):
                stats[niche]["cpm_min_global"] = 0
        
        return stats
