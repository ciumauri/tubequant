"""
Engine avançado de estimativa de ganhos com CPM por nicho e país.
Evolução do EarningsEstimator original com mais precisão e flexibilidade.

Documentação do cálculo (para auditoria e análise de furos):
  docs/EARNINGS_ESTIMATOR_CALCULO.md
"""
from typing import Tuple, Optional, Dict, List
from datetime import datetime, timedelta, timezone
import logging
from sqlalchemy.orm import Session

from app.models.cpm_config import CPMConfig
from app.models.channel import Channel, UserChannel
from app.repositories.channel_repository import ChannelRepository
from app.repositories.channel_snapshot_repository import ChannelSnapshotRepository
from app.repositories.video_repository import VideoRepository

logger = logging.getLogger(__name__)

# Mapeamento: segmento da URL Wikipedia (topicIds do YouTube) -> chave de nicho em cpm_configs
# Ex.: topicIds = ["https://en.wikipedia.org/wiki/Sports"] -> niche "esportes"
YOUTUBE_TOPIC_TO_NICHE: Dict[str, str] = {
    "sports": "esportes",
    "video_game": "jogos",
    "gaming": "jogos",
    "entertainment": "entretenimento",
    "finance": "financas",
    "business": "negócios",
    "technology": "tecnologia",
    "music": "música",
    "comedy": "comédia",
    "education": "educação",
    "beauty": "beleza",
    "fashion": "moda",
    "food": "culinária",
    "travel": "viagem",
    "health": "saúde",
}


class AdvancedEarningsEstimator:
    """Engine avançado para estimativa de ganhos com CPM granular."""

    def __init__(self, db: Session):
        self.db = db
        self.channel_repo = ChannelRepository(db)
        self.snapshot_repo = ChannelSnapshotRepository(db)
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

    def _infer_niche_from_topic_ids(self, topic_ids: List[str]) -> Optional[str]:
        """Mapeia topicIds do YouTube (URLs Wikipedia) para chave de nicho em cpm_configs."""
        if not topic_ids:
            return None
        for url in topic_ids:
            if not isinstance(url, str) or "/" not in url:
                continue
            # Ex.: https://en.wikipedia.org/wiki/Sports -> "Sports"
            segment = url.rstrip("/").split("/")[-1].replace("_", " ").lower()
            for key, niche in YOUTUBE_TOPIC_TO_NICHE.items():
                if key in segment or segment.replace(" ", "_") == key:
                    return niche
        return None

    def get_cpm_for_channel(
        self,
        channel_id: str,
        country_code: Optional[str] = None,
        youtube_api_key: Optional[str] = None,
        topic_ids: Optional[List[str]] = None,
    ) -> Tuple[float, float, float]:
        """
        Retorna CPM (min, max, avg) para um canal específico.
        Nicho: UserChannel.category > inferido por topic_ids (YouTube) > default.
        """
        configs = self._load_cpm_configs()
        user_channel = self.db.query(UserChannel).filter(
            UserChannel.channel_id == channel_id
        ).first()

        if user_channel and user_channel.category:
            niche = user_channel.category.lower()
        else:
            # Canal não rastreado: inferir nicho por topicIds da API
            if topic_ids:
                niche = self._infer_niche_from_topic_ids(topic_ids) or "default"
            elif youtube_api_key and youtube_api_key.strip():
                try:
                    from app.services.youtube_resolve import get_channel_details
                    details = get_channel_details(channel_id, api_key=youtube_api_key)
                    topic_ids = details.get("topic_ids") or []
                    niche = self._infer_niche_from_topic_ids(topic_ids) or "default"
                except Exception as e:
                    logger.debug("Falha ao obter topic_ids para CPM: %s", e)
                    niche = "default"
            else:
                niche = "default"

        country = (country_code or "us").lower()

        keys_to_try = [
            f"{niche}_{country}",
            f"{niche}_us",
            f"default_{country}",
            "default_us",
        ]
        for key in keys_to_try:
            if key in configs:
                config = configs[key]
                return config["cpm_min"], config["cpm_max"], config["cpm_avg"]

        logger.warning("CPM não encontrado para %s_%s, usando fallback", niche, country)
        return 0.5, 2.5, 1.5

    def estimate_channel_earnings(
        self,
        channel_id: str,
        period_days: int = 30,
        country_code: Optional[str] = None,
        youtube_api_key: Optional[str] = None,
        topic_ids: Optional[List[str]] = None,
    ) -> Dict:
        """
        Estima ganhos de um canal para um período.
        youtube_api_key: usado para inferir nicho por topicIds quando canal não está rastreado.
        topic_ids: opcional; se já tiver da API, evita nova chamada.
        """
        channel = self.channel_repo.get_by_id(channel_id)
        if not channel:
            return {"error": "Canal não encontrado"}

        cpm_min, cpm_max, cpm_avg = self.get_cpm_for_channel(
            channel_id, country_code, youtube_api_key=youtube_api_key, topic_ids=topic_ids
        )
        
        estimated_monthly_views = self._estimate_monthly_views(channel, period_days)
        
        # Ganhos = (views_mensais / 1000) * CPM (USD)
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
        """
        Views mensais: prioriza (1) delta de snapshots 30d, (2) uploads reais dos últimos 30d
        no DB × média por vídeo, (3) fórmula com teto dinâmico (até 400 uploads/mês para canais enormes).
        Ver docs/EARNINGS_ESTIMATOR_CALCULO.md.
        """
        # 1) Prioridade: views ganhas nos últimos 30 dias (snapshots reais)
        views_30d = self.snapshot_repo.get_views_gained_30d(channel.id)
        if views_30d is not None and views_30d >= 0:
            return views_30d

        # 2) Uploads reais nos últimos 30 dias (quando temos vídeos no DB)
        since = datetime.now(timezone.utc) - timedelta(days=30)
        actual_uploads = self.video_repo.count_published_since(channel.id, since)
        if (
            actual_uploads > 0
            and channel.video_count
            and channel.video_count > 0
            and channel.view_count
        ):
            avg_views_per_video = channel.view_count / channel.video_count
            return int(avg_views_per_video * actual_uploads)

        # 3) Fallback: média histórica × frequência com teto dinâmico (não fixo em 30)
        if channel.video_count and channel.video_count > 0 and channel.view_count:
            avg_views_per_video = channel.view_count / channel.video_count
            # Teto dinâmico: canais com milhares de vídeos podem ter 100–400 uploads/mês
            if channel.video_count > 10000:
                uploads_per_month = min(400, max(30, channel.video_count // 50))
            elif channel.video_count > 1000:
                uploads_per_month = min(200, max(30, channel.video_count // 30))
            elif channel.video_count > 100:
                uploads_per_month = 15
            else:
                uploads_per_month = 8
            monthly_views = avg_views_per_video * uploads_per_month
        else:
            monthly_views = (channel.view_count or 0) / 12

        if channel.avg_views_baseline:
            baseline_ratio = channel.avg_views_baseline / max(1, monthly_views / 30)
            if 0.5 <= baseline_ratio <= 2.0:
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
