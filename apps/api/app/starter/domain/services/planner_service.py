"""
Serviço de geração de planos de conteúdo (domínio Starter).
Funções puras: recebem dados já resolvidos e retornam estrutura do plano (sem Session/repos).
"""
from typing import List, Dict, Optional, Any


class PlannerService:
    """
    Gera estrutura de dias, milestones e métricas do plano.
    Não acessa banco nem repositórios; recebe apenas dados primitivos/estruturas.
    """

    @staticmethod
    def build_plan_days(
        niche_name: str,
        subniche_name: Optional[str],
        period_days: int,
        format_type: str = "shorts",
        effort_type: str = "30min",
        mode_type: str = "viral",
    ) -> List[Dict[str, Any]]:
        """
        Gera os dias do plano com tarefas por dia: topic, title, hook, script, CTA, etc.
        mode: safe | viral | authority.
        """
        sub_name = subniche_name or niche_name
        days_list = []
        topic_templates = [
            f"Por que {sub_name} importa?",
            f"O maior erro em {sub_name} (e como evitar)",
            f"3 dicas rápidas sobre {niche_name}",
            f"O que ninguém te conta sobre {sub_name}",
            f"Como começar em {sub_name} hoje",
            f"Resultados reais em {niche_name}",
            f"Próximos passos em {sub_name}",
        ]
        duration = (
            "45-60s"
            if format_type == "shorts"
            else "8-12 min"
            if format_type == "long"
            else "45s ou 8 min"
        )
        publishing_default = (
            "18:00" if effort_type == "15min" else "19:00" if effort_type == "30min" else "20:00"
        )
        estimated_sec = 45 if format_type == "shorts" else 600

        for day_num in range(1, min(period_days + 1, 31)):
            topic = topic_templates[(day_num - 1) % len(topic_templates)]
            title = f"Isso aqui vai mudar como você vê {sub_name} (Dia {day_num})"
            hook = (
                f"Você tá cometendo esse erro em {niche_name} e nem percebe. Nesse vídeo você descobre."
            )
            script_blocks = [
                hook,
                f"Hoje a gente fala de {topic.lower()}.",
                f"O que a maioria não sabe sobre {sub_name}: vale a pena focar no básico antes de avançar.",
                "Se inscreve, ativa o sininho e comenta qual sua maior dúvida sobre o assunto.",
            ]
            cta = "Se inscreve e ativa o sininho para não perder os próximos vídeos."
            hashtags = [
                f"#{niche_name.replace(' ', '')}",
                f"#{sub_name.replace(' ', '')}",
                "#shorts",
                "#dica",
            ]
            if format_type == "long":
                hashtags = [h for h in hashtags if h != "#shorts"] + ["#youtube"]
            retention_tip = "Comece forte nos primeiros 3 segundos. Mantenha o ritmo e recapitule o gancho no final."
            difficulty = (
                "easy" if mode_type == "safe" else "medium" if mode_type == "authority" else "easy"
            )
            days_list.append({
                "day": day_num,
                "topic": topic,
                "title": title,
                "hook": hook,
                "script": script_blocks,
                "cta": cta,
                "hashtags": hashtags,
                "duration": duration,
                "publishing_time": publishing_default,
                "estimatedDurationSec": estimated_sec,
                "bestPostingTime": publishing_default,
                "difficulty": difficulty,
                "retention_tip": retention_tip,
                "thumbnail_prompt": f"Thumbnail sobre {topic}: rosto expressivo, texto de impacto.",
                "retention_tips": [retention_tip],
            })
        return days_list

    @staticmethod
    def build_milestones(period_days: int) -> List[Dict[str, Any]]:
        """Gera marcos de progresso para o plano."""
        if period_days >= 30:
            return [
                {"day": 7, "title": "Primeiro Vídeo Publicado", "description": "Publique seu primeiro vídeo no nicho"},
                {"day": 14, "title": "Análise Inicial", "description": "Analise as métricas do primeiro vídeo"},
                {"day": 30, "title": "Consolidação", "description": "Consolide sua estratégia baseado nos resultados"},
            ]
        if period_days >= 14:
            return [
                {"day": 3, "title": "Primeiro Vídeo", "description": "Publique seu primeiro vídeo"},
                {"day": 7, "title": "Ajustes", "description": "Faça ajustes baseado no feedback"},
                {"day": 14, "title": "Resultados", "description": "Analise os resultados do período"},
            ]
        return [
            {"day": 1, "title": "Planejamento", "description": "Planeje seu primeiro vídeo"},
            {"day": period_days // 2, "title": "Execução", "description": "Publique seu vídeo"},
            {"day": period_days, "title": "Análise", "description": "Analise os resultados"},
        ]

    @staticmethod
    def calculate_estimated_videos(period_days: int, time_available_hours: Optional[int]) -> int:
        """Calcula número estimado de vídeos baseado no tempo disponível."""
        if not time_available_hours:
            return max(1, period_days // 3)
        videos_per_day = time_available_hours / 24 / 4
        return max(1, int(period_days * videos_per_day))

    @staticmethod
    def _score_value(s: Optional[Any]) -> float:
        """Extrai valor numérico de score (objeto com .score ou número). Suporta mocks em testes."""
        if s is None:
            return 50.0
        if isinstance(s, (int, float)):
            return float(s)
        v = getattr(s, "score", s)
        try:
            return float(v) if v is not None else 50.0
        except (TypeError, ValueError):
            return 50.0

    @staticmethod
    def calculate_difficulty_level(
        niche_score: Optional[Any],
        subniche_score: Optional[Any],
    ) -> str:
        """Calcula nível de dificuldade baseado nos scores (objetos com .score ou float)."""
        score = PlannerService._score_value(subniche_score) if subniche_score is not None else PlannerService._score_value(niche_score)
        if score >= 80:
            return "easy"
        if score >= 60:
            return "medium"
        if score >= 40:
            return "hard"
        return "expert"

    @staticmethod
    def calculate_success_probability(
        niche_score: Optional[Any],
        subniche_score: Optional[Any],
        goal: Optional[str],
    ) -> float:
        """Calcula probabilidade de sucesso (objetos com .score, .monetization_score, .competition_score)."""
        def _score(s: Optional[Any], attr: str, default: float = 50.0) -> float:
            if s is None:
                return default
            if isinstance(s, (int, float)):
                return float(s)
            v = getattr(s, attr, default)
            try:
                return float(v) if v is not None else default
            except (TypeError, ValueError):
                return default

        base_score = _score(subniche_score, "score") if subniche_score is not None else _score(niche_score, "score")
        monetization = _score(subniche_score, "monetization_score") if subniche_score is not None else _score(niche_score, "monetization_score")
        competition = _score(subniche_score, "competition_score") if subniche_score is not None else _score(niche_score, "competition_score")

        if goal == "income":
            return min(95, base_score * 0.7 + (monetization / 100) * 30)
        if goal == "personal":
            return min(95, base_score * 0.6 + (1 - competition / 100) * 40)
        return min(95, base_score * 0.8 + 10)

    @staticmethod
    def build_day_variation(
        day_entry: Dict[str, Any],
        niche_name: str,
        subniche_name: str,
        day_number: int,
    ) -> Dict[str, Any]:
        """Gera variação (título, hook, script, CTA) para um dia. Não persiste."""
        title = f"Outra versão: {day_entry.get('topic', '')} — Dia {day_number}"
        hook = f"A maioria erra isso em {niche_name}. No vídeo de hoje você acerta."
        script = [
            hook,
            day_entry.get("topic", ""),
            f"Dica prática para {subniche_name}: foque em um ponto por vídeo.",
            "Se inscreve e ativa o sininho para não perder os próximos.",
        ]
        cta = "Comenta aqui qual sua dúvida que a gente responde nos próximos vídeos."
        return {
            "dayNumber": day_number,
            "newTitle": title,
            "newHook": hook,
            "newScript": script,
            "newCta": cta,
        }
