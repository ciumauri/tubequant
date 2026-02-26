"""
Classificador de vídeos em nichos e subnichos (domínio Starter).
Sem dependência de FastAPI/Session: recebe repositórios por injeção.
Aceita qualquer objeto "video-like" via Protocol (sem importar modelos ORM).
"""
import logging
from typing import List, Dict, Tuple, Optional, Any, Union
from typing import Protocol

logger = logging.getLogger(__name__)


class VideoLike(Protocol):
    """Objeto com dados mínimos para classificação (título, descrição, tags)."""

    id: str
    title: Optional[str]
    description: Optional[str]
    tags: Optional[Union[str, list]]


class NicheClassifier:
    """Classificador baseado em keywords e análise de texto."""

    def __init__(self, *, niche_repo: Any, subniche_repo: Any):
        self.niche_repo = niche_repo
        self.subniche_repo = subniche_repo

        self.niche_keywords = {
            "Tecnologia": [
                "tecnologia", "tech", "celular", "smartphone", "computador", "notebook",
                "software", "app", "aplicativo", "programação", "codigo", "dev",
                "ia", "inteligência artificial", "machine learning", "data science",
                "gadget", "eletrônicos", "hardware", "pc", "mobile", "web"
            ],
            "Games": [
                "jogo", "jogos", "gaming", "gameplay", "game", "gamer",
                "playstation", "xbox", "nintendo", "steam", "pc gaming",
                "mobile games", "console", "esports", "e-sports", "competitive"
            ],
            "Finanças": [
                "finanças", "dinheiro", "investimento", "investir", "bolsa", "ações",
                "crypto", "criptomoeda", "bitcoin", "ethereum", "trading", "day trade",
                "renda extra", "empreendedorismo", "negócios", "economia"
            ],
            "Educação": [
                "educação", "aprender", "curso", "aula", "estudo", "estudar",
                "escola", "faculdade", "universidade", "concurso", "vestibular",
                "inglês", "idioma", "matemática", "história", "ciência"
            ],
            "Entretenimento": [
                "comédia", "humor", "filme", "série", "netflix", "cinema",
                "música", "show", "concerto", "celebridade", "famosos",
                "reality show", "tv", "entretenimento", "diversão"
            ],
            "Beleza e Moda": [
                "beleza", "maquiagem", "makeup", "skincare", "cuidados", "moda",
                "roupa", "estilo", "tendência", "hair", "cabelo", "unha",
                "perfume", "cosméticos", "tutorial beleza"
            ],
            "Saúde e Fitness": [
                "saúde", "fitness", "academia", "treino", "exercício", "musculação",
                "dieta", "emagrecer", "peso", "nutrição", "alimentação",
                "yoga", "meditação", "bem estar", "corrida", "corrida de rua"
            ],
            "Comida e Receitas": [
                "comida", "receita", "cozinha", "culinária", "cozinhar", "prato",
                "sobremesa", "bolo", "torta", "salgado", "doce", "chef",
                "gastronomia", "food", "comida saudável", "vegano"
            ],
            "Viagens": [
                "viagem", "viajar", "turismo", "destino", "hotel", "pousada",
                "passagem", "avião", "carro", "estrada", "ferias", "férias",
                "roteiro", "dica viagem", "backpacking", "mochilão"
            ],
            "Automóveis": [
                "carro", "automóvel", "veículo", "motor", "mecânica", "tuning",
                "modificado", "custom", "restauração", "drift", "corrida",
                "moto", "motocicleta", "harley", "honda", "yamaha"
            ]
        }

        self.subniche_keywords = {
            "Programação": [
                "python", "javascript", "java", "react", "vue", "angular", "node",
                "frontend", "backend", "fullstack", "dev", "developer", "codigo",
                "programação", "algoritmo", "api", "database", "sql"
            ],
            "IA e Machine Learning": [
                "ia", "inteligência artificial", "machine learning", "deep learning",
                "neural network", "chatgpt", "gpt", "openai", "tensorflow",
                "pytorch", "data science", "big data", "analytics"
            ],
            "Smartphones": [
                "smartphone", "celular", "iphone", "samsung", "xiaomi", "android",
                "ios", "aplicativo", "app", "mobile", "telefone"
            ],
            "FPS": [
                "fps", "first person shooter", "cs", "counter strike", "valorant",
                "overwatch", "call of duty", "cod", "warzone", "apex legends"
            ],
            "RPG": [
                "rpg", "role playing game", "final fantasy", "skyrim", "witcher",
                "d&d", "dungeons", "mmorpg", "world of warcraft", "wow"
            ],
            "Mobile Games": [
                "mobile game", "jogo mobile", "clash", "clash royale", "clash of clans",
                "pokemon go", "among us", "mobile gaming", "jogo celular"
            ],
            "Criptomoedas": [
                "bitcoin", "btc", "ethereum", "eth", "altcoin", "crypto", "criptomoeda",
                "blockchain", "defi", "nft", "trading crypto", "mineração"
            ],
            "Bolsa de Valores": [
                "bolsa", "ações", "ibovespa", "b3", "investimento", "trade",
                "day trade", "swing trade", "posição", "analise técnica", "fundamentalista"
            ],
            "Maquiagem": [
                "maquiagem", "makeup", "base", "sombra", "batom", "rímel",
                "contorno", "iluminador", "tutorial maquiagem", "make artist"
            ],
            "Cabelos": [
                "cabelo", "hair", "corte", "coloração", "descoloração", "cacheado",
                "liso", "ondulado", "progressiva", "chapinha", "secador"
            ]
        }

    def classify_video(self, video: VideoLike) -> Tuple[Optional[int], Optional[int]]:
        """
        Classifica um vídeo em niche e subnicho.
        Returns:
            Tuple[niche_id, subniche_id] ou (None, None) se não classificar
        """
        try:
            text = self._extract_text_from_video(video)
            if not text or len(text.strip()) < 3:
                return None, None
            niche_id = self._classify_niche(text)
            subniche_id = None
            if niche_id:
                subniche_id = self._classify_subniche(text, niche_id)
            return niche_id, subniche_id
        except Exception as e:
            logger.error("Error classifying video %s: %s", getattr(video, "id", None), e)
            return None, None

    def _extract_text_from_video(self, video: VideoLike) -> str:
        text_parts = []
        if video.title:
            text_parts.append(video.title.lower())
        if getattr(video, "description", None):
            text_parts.append((video.description or "").lower())
        if getattr(video, "tags", None):
            tags = video.tags
            if isinstance(tags, str):
                text_parts.append(tags.lower())
            elif isinstance(tags, list):
                text_parts.append(" ".join(str(t) for t in tags).lower())
        return " ".join(text_parts)

    def _classify_niche(self, text: str) -> Optional[int]:
        scores = {}
        for niche_name, keywords in self.niche_keywords.items():
            score = self._calculate_match_score(text, keywords)
            if score > 0:
                scores[niche_name] = score
        if not scores:
            return None
        best_niche = max(scores, key=scores.get)
        niche = self.niche_repo.get_by_name(best_niche)
        if niche:
            return niche.id
        for n in self.niche_repo.get_all():
            if self._text_similarity(best_niche, n.name) > 0.8:
                return n.id
        return None

    def _classify_subniche(self, text: str, niche_id: int) -> Optional[int]:
        subniches = self.subniche_repo.get_by_niche_id(niche_id)
        if not subniches:
            return None
        scores = {}
        for subniche_name, keywords in self.subniche_keywords.items():
            score = self._calculate_match_score(text, keywords)
            if score > 0:
                scores[subniche_name] = score
        if not scores:
            return None
        best_subniche_name = max(scores, key=scores.get)
        for sub in subniches:
            if self._text_similarity(best_subniche_name, sub.name) > 0.8:
                return sub.id
        return None

    def _calculate_match_score(self, text: str, keywords: List[str]) -> float:
        if not text or not keywords:
            return 0.0
        text_lower = text.lower()
        score = 0.0
        for keyword in keywords:
            kw = keyword.lower()
            if kw in text_lower:
                score += 2.0
            for word in kw.split():
                if word in text_lower:
                    score += 0.5
        return score / len(keywords)

    def _text_similarity(self, text1: str, text2: str) -> float:
        if not text1 or not text2:
            return 0.0
        t1, t2 = text1.lower(), text2.lower()
        if t1 in t2 or t2 in t1:
            return 1.0
        w1, w2 = set(t1.split()), set(t2.split())
        if not w1 or not w2:
            return 0.0
        inter = len(w1 & w2)
        union = len(w1 | w2)
        return inter / union if union else 0.0

    def batch_classify_videos(self, videos: List[VideoLike]) -> Dict[str, Tuple[Optional[int], Optional[int]]]:
        return {getattr(v, "id", str(i)): self.classify_video(v) for i, v in enumerate(videos)}

    def get_classification_stats(self) -> Dict[str, int]:
        all_niches = self.niche_repo.get_all()
        all_subniches: List[Any] = []
        for n in all_niches:
            all_subniches.extend(self.subniche_repo.get_by_niche_id(n.id))
        return {
            "total_niches": len(all_niches),
            "total_subniches": len(all_subniches),
            "niche_keywords_count": len(self.niche_keywords),
            "subniche_keywords_count": len(self.subniche_keywords),
        }
