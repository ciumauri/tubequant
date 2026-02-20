"""Serviço de classificação de vídeos em nichos e subnichos."""
import re
from typing import List, Dict, Tuple, Optional
from collections import Counter
import logging

from sqlalchemy.orm import Session
from app.models.niche import Niche, Subniche
from app.models.video import Video
from app.repositories.niche_repository import NicheRepository, SubnicheRepository

logger = logging.getLogger(__name__)


class NicheClassifier:
    """Classificador baseado em keywords e análise de texto."""
    
    def __init__(self, db: Session):
        self.db = db
        self.niche_repo = NicheRepository(db)
        self.subniche_repo = SubnicheRepository(db)
        
        # Keywords mapeadas para nichos (expansível)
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
        
        # Keywords mapeadas para subnichos (mais específicas)
        self.subniche_keywords = {
            # Tecnologia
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
            
            # Games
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
            
            # Finanças
            "Criptomoedas": [
                "bitcoin", "btc", "ethereum", "eth", "altcoin", "crypto", "criptomoeda",
                "blockchain", "defi", "nft", "trading crypto", "mineração"
            ],
            "Bolsa de Valores": [
                "bolsa", "ações", "ibovespa", "b3", "investimento", "trade",
                "day trade", "swing trade", "posição", "analise técnica", "fundamentalista"
            ],
            
            # Beleza e Moda
            "Maquiagem": [
                "maquiagem", "makeup", "base", "sombra", "batom", "rímel",
                "contorno", "iluminador", "tutorial maquiagem", "make artist"
            ],
            "Cabelos": [
                "cabelo", "hair", "corte", "coloração", "descoloração", "cacheado",
                "liso", "ondulado", "progressiva", "chapinha", "secador"
            ]
        }

    def classify_video(self, video: Video) -> Tuple[Optional[int], Optional[int]]:
        """
        Classifica um vídeo em niche e subnicho.
        
        Returns:
            Tuple[niche_id, subniche_id] ou (None, None) se não classificar
        """
        try:
            # Extrair texto do vídeo
            text = self._extract_text_from_video(video)
            
            if not text or len(text.strip()) < 3:
                return None, None
            
            # Classificar em nicho
            niche_id = self._classify_niche(text)
            
            # Se encontrou niche, tentar classificar subnicho
            subniche_id = None
            if niche_id:
                subniche_id = self._classify_subniche(text, niche_id)
            
            return niche_id, subniche_id
            
        except Exception as e:
            logger.error(f"Error classifying video {video.id}: {e}")
            return None, None

    def _extract_text_from_video(self, video: Video) -> str:
        """Extrai texto relevante do vídeo para classificação."""
        text_parts = []
        
        # Adicionar título (mais importante)
        if video.title:
            text_parts.append(video.title.lower())
        
        # Adicionar descrição
        if hasattr(video, 'description') and video.description:
            text_parts.append(video.description.lower())
        
        # Adicionar tags (se disponível)
        if hasattr(video, 'tags') and video.tags:
            if isinstance(video.tags, str):
                text_parts.append(video.tags.lower())
            elif isinstance(video.tags, list):
                text_parts.append(' '.join(video.tags).lower())
        
        return ' '.join(text_parts)

    def _classify_niche(self, text: str) -> Optional[int]:
        """Classifica o texto em um niche."""
        scores = {}
        
        for niche_name, keywords in self.niche_keywords.items():
            score = self._calculate_match_score(text, keywords)
            if score > 0:
                scores[niche_name] = score
        
        if not scores:
            return None
        
        # Retornar o niche com maior score
        best_niche = max(scores, key=scores.get)
        
        # Buscar niche no banco
        niche = self.niche_repo.get_by_name(best_niche)
        if niche:
            return niche.id
        
        # Se não encontrar, buscar por similaridade
        all_niches = self.niche_repo.get_all()
        for niche in all_niches:
            if self._text_similarity(best_niche, niche.name) > 0.8:
                return niche.id
        
        return None

    def _classify_subniche(self, text: str, niche_id: int) -> Optional[int]:
        """Classifica o texto em um subnicho dentro do niche especificado."""
        # Buscar subnichos do niche
        subniches = self.subniche_repo.get_by_niche_id(niche_id)
        
        if not subniches:
            return None
        
        scores = {}
        
        # Tentar classificar usando keywords de subnichos
        for subniche_name, keywords in self.subniche_keywords.items():
            score = self._calculate_match_score(text, keywords)
            if score > 0:
                scores[subniche_name] = score
        
        if not scores:
            return None
        
        # Encontrar o subnicho correspondente
        best_subniche_name = max(scores, key=scores.get)
        
        for subniche in subniches:
            if self._text_similarity(best_subniche_name, subniche.name) > 0.8:
                return subniche.id
        
        return None

    def _calculate_match_score(self, text: str, keywords: List[str]) -> float:
        """Calcula score de matching entre texto e keywords."""
        if not text or not keywords:
            return 0.0
        
        text_lower = text.lower()
        score = 0.0
        
        for keyword in keywords:
            keyword_lower = keyword.lower()
            
            # Matching exato
            if keyword_lower in text_lower:
                score += 2.0
            
            # Matching de palavras individuais
            keyword_words = keyword_lower.split()
            for word in keyword_words:
                if word in text_lower:
                    score += 0.5
        
        # Normalizar pelo número de keywords
        return score / len(keywords)

    def _text_similarity(self, text1: str, text2: str) -> float:
        """Calcula similaridade simples entre dois textos."""
        if not text1 or not text2:
            return 0.0
        
        text1_lower = text1.lower()
        text2_lower = text2.lower()
        
        # Similaridade por substring
        if text1_lower in text2_lower or text2_lower in text1_lower:
            return 1.0
        
        # Similaridade por palavras
        words1 = set(text1_lower.split())
        words2 = set(text2_lower.split())
        
        if not words1 or not words2:
            return 0.0
        
        intersection = words1.intersection(words2)
        union = words1.union(words2)
        
        return len(intersection) / len(union) if union else 0.0

    def batch_classify_videos(self, videos: List[Video]) -> Dict[str, Tuple[Optional[int], Optional[int]]]:
        """
        Classifica múltiplos vídeos em batch.
        
        Returns:
            Dict[video_id, (niche_id, subniche_id)]
        """
        results = {}
        
        for video in videos:
            niche_id, subniche_id = self.classify_video(video)
            results[video.id] = (niche_id, subniche_id)
        
        return results

    def get_classification_stats(self) -> Dict[str, int]:
        """Retorna estatísticas de classificação."""
        stats = {
            "total_niches": len(self.niche_repo.get_all()),
            "total_subniches": len(self.subniche_repo.get_all()),
            "niche_keywords_count": len(self.niche_keywords),
            "subniche_keywords_count": len(self.subniche_keywords)
        }
        return stats
