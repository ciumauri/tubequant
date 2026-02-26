"""
Value object e calculator centralizado para score de oportunidade (domínio Starter).
Único local para fórmula e pesos — usado por ScoringEngine e worker recommender.
"""
from dataclasses import dataclass


# Pesos da fórmula (único local para alteração)
WEIGHT_GROWTH = 0.35
WEIGHT_OUTLIER = 0.25
WEIGHT_MONETIZATION = 0.25
WEIGHT_COMPETITION = 0.15


@dataclass(frozen=True)
class OpportunityScore:
    """
    Value object com o score total e os componentes (0–100).
    competition é o score bruto de competição; no cálculo final usa-se (100 - competition).
    """
    total: float
    growth: float
    outlier: float
    monetization: float
    competition: float

    @property
    def competition_normalized(self) -> float:
        """Competição invertida: menor competição = maior score."""
        return 100.0 - min(100, max(0, self.competition))


class OpportunityScoreCalculator:
    """
    Calcula o score total a partir dos quatro componentes, usando os pesos centralizados.
    """

    def __init__(
        self,
        *,
        weight_growth: float = WEIGHT_GROWTH,
        weight_outlier: float = WEIGHT_OUTLIER,
        weight_monetization: float = WEIGHT_MONETIZATION,
        weight_competition: float = WEIGHT_COMPETITION,
    ):
        self.weight_growth = weight_growth
        self.weight_outlier = weight_outlier
        self.weight_monetization = weight_monetization
        self.weight_competition = weight_competition

    def compute(
        self,
        growth: float,
        outlier: float,
        monetization: float,
        competition: float,
    ) -> OpportunityScore:
        """
        Calcula o score total: (Growth*W1) + (Outlier*W2) + (Monetization*W3) + (LowCompetition*W4).
        competition é o score bruto (alta competição = número alto); internamente usa (100 - competition).
        """
        g = min(100, max(0, float(growth)))
        o = min(100, max(0, float(outlier)))
        m = min(100, max(0, float(monetization)))
        c = min(100, max(0, float(competition)))
        low_competition = 100 - c
        total = (
            g * self.weight_growth
            + o * self.weight_outlier
            + m * self.weight_monetization
            + low_competition * self.weight_competition
        )
        total = min(100, max(0, total))
        return OpportunityScore(
            total=round(total, 2),
            growth=round(g, 2),
            outlier=round(o, 2),
            monetization=round(m, 2),
            competition=round(c, 2),
        )


# Instância padrão (pesos do módulo)
default_calculator = OpportunityScoreCalculator()
