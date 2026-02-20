"""
Motor de cálculo de scores de oportunidade para nichos e subnichos (domínio Starter).
Sem dependência de FastAPI nem de Session: recebe repositórios via injeção.
Fórmula e pesos centralizados em OpportunityScoreCalculator (starter.domain.opportunity_score).
"""
import logging
from typing import Any

from app.starter.domain.opportunity_score import (
    OpportunityScore,
    OpportunityScoreCalculator,
    default_calculator,
)

logger = logging.getLogger(__name__)


class ScoringEngine:
    """
    Calcula scores de oportunidade para nichos e subnichos.
    Fórmula: (Growth*W1) + (Outlier*W2) + (Monetization*W3) + (LowCompetition*W4).
    """

    def __init__(
        self,
        *,
        channel_repo: Any,
        video_repo: Any,
        niche_repo: Any,
        subniche_repo: Any,
        niche_score_repo: Any,
        subniche_score_repo: Any,
        user_channel_repo: Any,
        cpm_repo: Any,
    ):
        self.channel_repo = channel_repo
        self.video_repo = video_repo
        self.niche_repo = niche_repo
        self.subniche_repo = subniche_repo
        self.niche_score_repo = niche_score_repo
        self.subniche_score_repo = subniche_score_repo
        self.user_channel_repo = user_channel_repo
        self.cpm_repo = cpm_repo
        self._calculator = default_calculator

    def calculate_niche_opportunity_score(self, niche_id: int) -> OpportunityScore:
        """Retorna o value object com total e componentes (para persistência no worker)."""
        growth_score = self._calculate_growth_score(niche_id)
        outlier_score = self._calculate_outlier_score(niche_id)
        monetization_score = self._calculate_monetization_score(niche_id)
        competition_score = self._calculate_competition_score(niche_id)
        return self._calculator.compute(
            growth_score, outlier_score, monetization_score, competition_score
        )

    def calculate_niche_score(self, niche_id: int) -> float:
        return self.calculate_niche_opportunity_score(niche_id).total

    def _calculate_growth_score(self, niche_id: int) -> float:
        try:
            user_channels = self.user_channel_repo.get_all_with_categories()
            niche_channels = [
                uc.channel
                for uc in user_channels
                if uc.category and self._category_matches_niche(uc.category, niche_id)
            ]
            if len(niche_channels) < 3:
                return 30.0
            total_growth_score = 0
            valid_channels = 0
            for channel in niche_channels:
                if channel.view_count and channel.sub_count:
                    views_score = min(50, (channel.view_count / 100000) * 10)
                    subs_score = min(50, (channel.sub_count / 10000) * 10)
                    total_growth_score += views_score + subs_score
                    valid_channels += 1
            if valid_channels == 0:
                return 30.0
            avg_growth = total_growth_score / valid_channels
            return min(100, max(0, avg_growth))
        except Exception as e:
            logger.error("Error calculating growth score for niche %s: %s", niche_id, e)
            return 50.0

    def _calculate_outlier_score(self, niche_id: int) -> float:
        try:
            user_channels = self.user_channel_repo.get_all_with_categories()
            niche_channels = [
                uc.channel
                for uc in user_channels
                if uc.category and self._category_matches_niche(uc.category, niche_id)
            ]
            if len(niche_channels) == 0:
                return 20.0
            channel_ids = [ch.id for ch in niche_channels]
            videos = self.video_repo.list_by_channel_ids(channel_ids, outliers_only=False)
            if len(videos) < 10:
                return 25.0
            outlier_count = len([v for v in videos if v.is_outlier])
            outlier_rate = (outlier_count / len(videos)) * 100
            if 10 <= outlier_rate <= 30:
                return min(100, outlier_rate * 3)
            if outlier_rate < 10:
                return min(100, outlier_rate * 2)
            return min(100, 90 - (outlier_rate - 30))
        except Exception as e:
            logger.error("Error calculating outlier score for niche %s: %s", niche_id, e)
            return 40.0

    def _get_default_cpm(self, country: str) -> float:
        """CPM padrão por país (usa list_cpm_configs quando disponível)."""
        try:
            if hasattr(self.cpm_repo, "list_cpm_configs"):
                configs = self.cpm_repo.list_cpm_configs(country_code=country, active_only=True)
                if configs:
                    return getattr(configs[0], "cpm_avg", None) or getattr(configs[0], "cpm", 2.0)
            if hasattr(self.cpm_repo, "get_by_country"):
                cfg = self.cpm_repo.get_by_country(country)
                if cfg:
                    return getattr(cfg, "cpm", None) or getattr(cfg, "cpm_avg", 2.0)
        except Exception:
            pass
        return 2.0

    def _calculate_monetization_score(self, niche_id: int) -> float:
        try:
            user_channels = self.user_channel_repo.get_all_with_categories()
            niche_channels = [
                uc.channel
                for uc in user_channels
                if uc.category and self._category_matches_niche(uc.category, niche_id)
            ]
            if len(niche_channels) == 0:
                return 30.0
            base_cpm = self._get_default_cpm("BR")
            channel_ids = [ch.id for ch in niche_channels]
            videos = self.video_repo.list_by_channel_ids(channel_ids, outliers_only=False)
            if len(videos) == 0:
                return 30.0
            total_views = sum(v.total_views or 0 for v in videos)
            avg_views_per_video = total_views / len(videos)
            potential_earnings_per_video = (avg_views_per_video / 1000) * base_cpm
            if potential_earnings_per_video >= 100:
                return 95.0
            if potential_earnings_per_video >= 50:
                return 80.0
            if potential_earnings_per_video >= 20:
                return 65.0
            if potential_earnings_per_video >= 10:
                return 50.0
            if potential_earnings_per_video >= 5:
                return 35.0
            return 20.0
        except Exception as e:
            logger.error("Error calculating monetization score for niche %s: %s", niche_id, e)
            return 50.0

    def _calculate_competition_score(self, niche_id: int) -> float:
        try:
            user_channels = self.user_channel_repo.get_all_with_categories()
            niche_channels = [
                uc.channel
                for uc in user_channels
                if uc.category and self._category_matches_niche(uc.category, niche_id)
            ]
            channel_count = len(niche_channels)
            if channel_count == 0:
                return 10.0
            channel_ids = [ch.id for ch in niche_channels]
            videos = self.video_repo.list_by_channel_ids(channel_ids, outliers_only=False)
            video_count = len(videos)
            if channel_count >= 50:
                channel_score = 80.0
            elif channel_count >= 20:
                channel_score = 60.0
            elif channel_count >= 10:
                channel_score = 40.0
            elif channel_count >= 5:
                channel_score = 25.0
            else:
                channel_score = 15.0
            density_bonus = 15.0 if video_count >= 1000 else 10.0 if video_count >= 500 else 5.0 if video_count >= 100 else 0.0
            return min(100, channel_score + density_bonus)
        except Exception as e:
            logger.error("Error calculating competition score for niche %s: %s", niche_id, e)
            return 50.0

    def _category_matches_niche(self, category: str, niche_id: int) -> bool:
        try:
            niche = self.niche_repo.get_by_id(niche_id)
            if not niche:
                return False
            cl = category.lower()
            nn = niche.name.lower()
            nc = (niche.category or "").lower()
            return cl == nn or cl == nc or nn in cl or cl in nn
        except Exception:
            return False

    def calculate_subniche_opportunity_score(self, subniche_id: int) -> OpportunityScore:
        """Retorna o value object com total e componentes (para persistência no worker)."""
        growth_score = self._calculate_subniche_growth_score(subniche_id)
        outlier_score = self._calculate_subniche_outlier_score(subniche_id)
        monetization_score = self._calculate_subniche_monetization_score(subniche_id)
        competition_score = self._calculate_subniche_competition_score(subniche_id)
        return self._calculator.compute(
            growth_score, outlier_score, monetization_score, competition_score
        )

    def calculate_subniche_score(self, subniche_id: int) -> float:
        return self.calculate_subniche_opportunity_score(subniche_id).total

    def _calculate_subniche_growth_score(self, subniche_id: int) -> float:
        try:
            subniche = self.subniche_repo.get_by_id(subniche_id)
            if not subniche:
                return 25.0
            user_channels = self.user_channel_repo.get_all_with_categories()
            subniche_channels = [
                uc.channel
                for uc in user_channels
                if uc.category and self._category_matches_subniche(uc.category, subniche_id)
            ]
            if len(subniche_channels) < 2:
                return 25.0
            total = 0
            valid = 0
            for channel in subniche_channels:
                if channel.view_count and channel.sub_count:
                    vs = min(40, (channel.view_count / 150000) * 8)
                    ss = min(40, (channel.sub_count / 15000) * 8)
                    total += vs + ss
                    valid += 1
            if valid == 0:
                return 25.0
            return min(100, max(0, total / valid))
        except Exception as e:
            logger.error("Error calculating subniche growth score for %s: %s", subniche_id, e)
            return 45.0

    def _calculate_subniche_outlier_score(self, subniche_id: int) -> float:
        try:
            subniche = self.subniche_repo.get_by_id(subniche_id)
            if not subniche:
                return 20.0
            user_channels = self.user_channel_repo.get_all_with_categories()
            subniche_channels = [
                uc.channel
                for uc in user_channels
                if uc.category and self._category_matches_subniche(uc.category, subniche_id)
            ]
            if len(subniche_channels) == 0:
                return 15.0
            channel_ids = [ch.id for ch in subniche_channels]
            videos = self.video_repo.list_by_channel_ids(channel_ids, outliers_only=False)
            if len(videos) < 5:
                return 20.0
            outlier_count = len([v for v in videos if v.is_outlier])
            outlier_rate = (outlier_count / len(videos)) * 100
            if 15 <= outlier_rate <= 35:
                return min(100, outlier_rate * 2.5)
            if outlier_rate < 15:
                return min(100, outlier_rate * 2)
            return min(100, 85 - (outlier_rate - 35))
        except Exception as e:
            logger.error("Error calculating subniche outlier score for %s: %s", subniche_id, e)
            return 40.0

    def _calculate_subniche_monetization_score(self, subniche_id: int) -> float:
        try:
            subniche = self.subniche_repo.get_by_id(subniche_id)
            if not subniche:
                return 25.0
            user_channels = self.user_channel_repo.get_all_with_categories()
            subniche_channels = [
                uc.channel
                for uc in user_channels
                if uc.category and self._category_matches_subniche(uc.category, subniche_id)
            ]
            if len(subniche_channels) == 0:
                return 20.0
            base_cpm = self._get_default_cpm("BR")
            channel_ids = [ch.id for ch in subniche_channels]
            videos = self.video_repo.list_by_channel_ids(channel_ids, outliers_only=False)
            if len(videos) == 0:
                return 20.0
            total_views = sum(v.total_views or 0 for v in videos)
            avg_views = total_views / len(videos)
            potential = (avg_views / 1000) * base_cpm * 1.2
            if potential >= 50:
                return 90.0
            if potential >= 25:
                return 75.0
            if potential >= 15:
                return 60.0
            if potential >= 8:
                return 45.0
            if potential >= 4:
                return 30.0
            return 18.0
        except Exception as e:
            logger.error("Error calculating subniche monetization score for %s: %s", subniche_id, e)
            return 55.0

    def _calculate_subniche_competition_score(self, subniche_id: int) -> float:
        try:
            subniche = self.subniche_repo.get_by_id(subniche_id)
            if not subniche:
                return 15.0
            user_channels = self.user_channel_repo.get_all_with_categories()
            subniche_channels = [
                uc.channel
                for uc in user_channels
                if uc.category and self._category_matches_subniche(uc.category, subniche_id)
            ]
            channel_count = len(subniche_channels)
            if channel_count == 0:
                return 5.0
            channel_ids = [ch.id for ch in subniche_channels]
            videos = self.video_repo.list_by_channel_ids(channel_ids, outliers_only=False)
            video_count = len(videos)
            if channel_count >= 30:
                channel_score = 70.0
            elif channel_count >= 15:
                channel_score = 55.0
            elif channel_count >= 8:
                channel_score = 40.0
            elif channel_count >= 4:
                channel_score = 25.0
            elif channel_count >= 2:
                channel_score = 15.0
            else:
                channel_score = 8.0
            density_bonus = 12.0 if video_count >= 500 else 8.0 if video_count >= 200 else 4.0 if video_count >= 50 else 0.0
            return min(100, channel_score + density_bonus)
        except Exception as e:
            logger.error("Error calculating subniche competition score for %s: %s", subniche_id, e)
            return 40.0

    def _category_matches_subniche(self, category: str, subniche_id: int) -> bool:
        try:
            subniche = self.subniche_repo.get_by_id(subniche_id)
            if not subniche:
                return False
            cl = category.lower()
            sn = subniche.name.lower()
            return cl == sn or sn in cl or cl in sn
        except Exception:
            return False
