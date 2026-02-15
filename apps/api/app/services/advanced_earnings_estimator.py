"""
Engine avançado de estimativa de ganhos com CPM por nicho e país.
Evolução do EarningsEstimator original com mais precisão e flexibilidade.
"""
from typing import Tuple, Optional, Dict, List
from datetime import datetime, timedelta
import logging
from sqlalchemy.orm import Session

from app.models.cpm_config import CPMConfig, CountryInfo
from app.models.channel import Channel, UserChannel
from app.models.video import Video
from app.repositories.channel_repository import ChannelRepository
from app.repositories.video_repository import VideoRepository

logger = logging.getLogger(__name__)


class AdvancedEarningsEstimator:
    """Engine avançado para estimativa de ganhos com CPM granular."""
    
    def __init__(self, db: Session):
        self.db = db
        self.channel_repo = ChannelRepository(db)
        self.video_repo = VideoRepository(db)
        
        # Cache em memória para configs de CPM (atualiza a cada 1h)
        self._cpm_cache = {}
        self._cache_timestamp = None
        self._cache_ttl = timedelta(hours=1)

    def _load_cpm_configs(self) -> Dict[str, Dict]:
        """Carrega configurações de CPM do banco com cache."""
        now = datetime.utcnow()
        
        # Verificar cache
        if (self._cache_timestamp and 
            now - self._cache_timestamp < self._cache_ttl and 
            self._cpm_cache):
            return self._cpm_cache
        
        # Carregar do banco
        configs = self.db.query(CPMConfig).filter(CPMConfig.is_active == True).all()
        
        cache = {}
        for config in configs:
            key = f"{config.niche.lower()}_{config.country_code.lower()}"
            cache[key] = {
                "cpm_min": config.cpm_min,
                "cpm_max": config.cpm_max,
                "cpm_avg": config.cpm_avg,
                "niche": config.niche,
                "country_code": config.country_code
            }
        
        self._cpm_cache = cache
        self._cache_timestamp = now
        
        logger.info(f"Carregadas {len(configs)} configurações de CPM")
        return cache

    def get_cpm_for_channel(
        self, 
        channel_id: str, 
        country_code: Optional[str] = None
    ) -> Tuple[float, float, float]:
        """
        Retorna CPM (min, max, avg) para um canal específico.
        Prioridade: 1) nicho+país, 2) nicho+global, 3) default+país, 4) default global
        """
        configs = self._load_cpm_configs()
        
        # Nicho do canal (UserChannel.category). CPM é por nicho, não por categoria YouTube. Ver docs/CATEGORIA_VS_NICHO.md.
        user_channel = self.db.query(UserChannel).filter(
            UserChannel.channel_id == channel_id
        ).first()
        
        niche = user_channel.category.lower() if user_channel and user_channel.category else "default"
        country = country_code.lower() if country_code else "us"  # Default US
        
        # Tentativas em ordem de prioridade
        keys_to_try = [
            f"{niche}_{country}",    # niche+país específico
            f"{niche}_us",           # niche+global (US como base)
            f"default_{country}",    # default+país
            "default_us"             # default global
        ]
        
        for key in keys_to_try:
            if key in configs:
                config = configs[key]
                return config["cpm_min"], config["cpm_max"], config["cpm_avg"]
        
        # Fallback hardcoded (valores conservadores)
        logger.warning(f"CPM não encontrado para {niche}_{country}, usando fallback")
        return 0.5, 2.5, 1.5

    def estimate_channel_earnings(
        self,
        channel_id: str,
        period_days: int = 30,
        country_code: Optional[str] = None
    ) -> Dict:
        """
        Estima ganhos de um canal para um período.
        
        Args:
            channel_id: ID do canal
            period_days: Período em dias (default: 30)
            country_code: Código do país (ISO 2)
        
        Returns:
            Dict com estimativas detalhadas
        """
        channel = self.channel_repo.get_by_id(channel_id)
        if not channel:
            return {"error": "Canal não encontrado"}
        
        # Obter CPMs
        cpm_min, cpm_max, cpm_avg = self.get_cpm_for_channel(channel_id, country_code)
        
        # Estimar views mensais baseado no histórico
        estimated_monthly_views = self._estimate_monthly_views(channel, period_days)
        
        # Calcular ganhos
        earnings_min = (estimated_monthly_views / 1000) * cpm_min
        earnings_max = (estimated_monthly_views / 1000) * cpm_max
        earnings_avg = (estimated_monthly_views / 1000) * cpm_avg
        
        # Projeção anual
        annual_min = earnings_min * 12
        annual_max = earnings_max * 12
        annual_avg = earnings_avg * 12
        
        return {
            "channel_id": channel_id,
            "period_days": period_days,
            "estimated_monthly_views": estimated_monthly_views,
            "cpm": {
                "min": cpm_min,
                "max": cpm_max,
                "avg": cpm_avg,
                "country_code": country_code or "US"
            },
            "earnings_monthly": {
                "min_usd": round(earnings_min, 2),
                "max_usd": round(earnings_max, 2),
                "avg_usd": round(earnings_avg, 2)
            },
            "earnings_annual": {
                "min_usd": round(annual_min, 2),
                "max_usd": round(annual_max, 2),
                "avg_usd": round(annual_avg, 2)
            },
            "confidence": self._calculate_confidence(channel, estimated_monthly_views)
        }

    def _estimate_monthly_views(self, channel: Channel, period_days: int) -> int:
        """Estima views mensais baseado em dados do canal."""
        
        # Método 1: Baseado em views totais e idade do canal
        if channel.video_count and channel.video_count > 0:
            avg_views_per_video = channel.view_count / channel.video_count
            
            # Estimar frequência de upload baseada no tamanho
            if channel.video_count > 1000:
                uploads_per_month = 30  # Canal muito ativo
            elif channel.video_count > 100:
                uploads_per_month = 15  # Canal ativo
            else:
                uploads_per_month = 8   # Canal iniciante
            
            monthly_views = avg_views_per_video * uploads_per_month
        else:
            # Fallback: estimar baseado em views totais
            # Assumir canal com 1 ano de idade
            monthly_views = channel.view_count / 12 if channel.view_count else 0
        
        # Ajuste baseado no baseline de views (se disponível)
        if channel.avg_views_baseline:
            # Se o baseline for muito diferente da média, usar como referência
            baseline_ratio = channel.avg_views_baseline / max(1, monthly_views / 30)
            if 0.5 <= baseline_ratio <= 2.0:  # Razão razoável
                monthly_views = channel.avg_views_baseline * 30
        
        return max(0, int(monthly_views))

    def _calculate_confidence(self, channel: Channel, estimated_views: int) -> str:
        """Calcula nível de confiança da estimativa."""
        
        factors = []
        
        # Fator 1: Quantidade de vídeos
        if channel.video_count and channel.video_count > 100:
            factors.append("high")
        elif channel.video_count and channel.video_count > 20:
            factors.append("medium")
        else:
            factors.append("low")
        
        # Fator 2: Consistência (baseline vs média)
        if channel.avg_views_baseline and channel.view_count and channel.video_count:
            actual_avg = channel.view_count / channel.video_count
            ratio = channel.avg_views_baseline / max(1, actual_avg)
            if 0.8 <= ratio <= 1.2:
                factors.append("high")
            elif 0.5 <= ratio <= 1.5:
                factors.append("medium")
            else:
                factors.append("low")
        else:
            factors.append("low")
        
        # Fator 3: Volume de views
        if estimated_views > 100000:
            factors.append("high")
        elif estimated_views > 10000:
            factors.append("medium")
        else:
            factors.append("low")
        
        # Calcular confiança
        high_count = factors.count("high")
        low_count = factors.count("low")
        
        if high_count >= 2:
            return "alta"
        elif low_count >= 2:
            return "baixa"
        else:
            return "média"

    def get_top_earning_channels(
        self, 
        limit: int = 50,
        country_code: Optional[str] = None
    ) -> List[Dict]:
        """
        Retorna os canais com maiores estimativas de ganhos.
        """
        # Buscar todos os canais rastreados
        channels = self.channel_repo.list_all_tracked()
        
        channel_earnings = []
        for channel in channels:
            earnings = self.estimate_channel_earnings(channel.id, 30, country_code)
            if "error" not in earnings:
                channel_earnings.append({
                    "channel_id": channel.id,
                    "title": channel.title,
                    "subscribers": channel.sub_count,
                    "estimated_monthly_earnings_avg": earnings["earnings_monthly"]["avg_usd"],
                    "confidence": earnings["confidence"],
                    "cpm_avg": earnings["cpm"]["avg"]
                })
        
        # Ordenar por ganhos estimados
        channel_earnings.sort(key=lambda x: x["estimated_monthly_earnings_avg"], reverse=True)
        
        return channel_earnings[:limit]

    def bulk_estimate_channels(
        self, 
        channel_ids: List[str],
        country_code: Optional[str] = None
    ) -> Dict[str, Dict]:
        """
        Estima ganhos para múltiplos canais (bulk operation).
        """
        results = {}
        
        for channel_id in channel_ids:
            results[channel_id] = self.estimate_channel_earnings(channel_id, 30, country_code)
        
        return results

    def get_cpm_benchmarks(self) -> Dict:
        """Retorna benchmarks de CPM por nicho e país."""
        configs = self._load_cpm_configs()
        
        # Agrupar por nicho
        niches = {}
        for key, config in configs.items():
            niche = config["niche"]
            if niche not in niches:
                niches[niche] = []
            
            niches[niche].append({
                "country": config["country_code"],
                "cpm_avg": config["cpm_avg"]
            })
        
        # Calcular estatísticas por nicho
        benchmarks = {}
        for niche, countries in niches.items():
            cpms = [c["cpm_avg"] for c in countries]
            benchmarks[niche] = {
                "countries": countries,
                "cpm_global_avg": sum(cpms) / len(cpms),
                "cpm_min": min(cpms),
                "cpm_max": max(cpms),
                "country_count": len(countries)
            }
        
        return benchmarks
