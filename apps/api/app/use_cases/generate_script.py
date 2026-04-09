import logging
import re
from typing import Optional, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.services.llm_gateway import LLMGateway
from app.models.outlier import OutlierPattern

logger = logging.getLogger(__name__)

class GenerateScriptUseCase:
    """
    Caso de uso para geração de roteiros determinísticos usando padrões do banco.

    Requer user_id para que o LLMGateway resolva as chaves de API do usuário (BYOK).
    """

    def __init__(self, db: Session, user_id: str, llm_gateway: Optional[LLMGateway] = None):
        self.db = db
        self.user_id = user_id
        self.llm_gateway = llm_gateway or LLMGateway(db=db, user_id=user_id)
    
    def execute(self, user_niche: str, topic: str, hook_style: str, target_words: Optional[int] = None) -> Dict[str, Any]:
        """
        Gera roteiro usando padrão determinístico do banco
        
        Args:
            user_niche: Nicho do usuário (ex: "Finanças", "Marketing")
            topic: Tópico específico (ex: "Dividendos", "SEO")
            hook_style: Estilo de gancho (ex: "contra_intuitivo", "beneficio_imediato")
            target_words: Palavras alvo (opcional)
            
        Returns:
            dict com roteiro gerado e metadados
        """
        try:
            # 1. BUSCA PADRÃO DETERMINÍSTICO
            pattern = self._select_best_pattern(target_words)
            
            if not pattern:
                raise Exception("Nenhum padrão outlier encontrado. Alimente o banco via CLI primeiro.")
            
            logger.info(f"Usando padrão: {pattern.video_id} (niche original: {pattern.niche_original})")
            
            # 2. GERAÇÃO DO ROTEIRO
            logger.info(f"Gerando roteiro para nicho: {user_niche} | tópico: {topic}")
            
            raw_script = self.llm_gateway.fill_pattern(
                neutral_structure=pattern.structure_neutral,
                user_niche=user_niche,
                topic=topic,
                hook_style=hook_style
            )
            
            # 3. SANITIZAÇÃO FINAL
            final_script = self._sanitize_script_output(raw_script)
            
            # 4. VALIDAÇÃO DE NICHO
            aviation_terms = self._check_aviation_contamination(final_script)
            if aviation_terms:
                logger.warning(f"Detectada contaminação de aviação: {aviation_terms}")
                # Tenta correção automática
                final_script = self._emergency_cleanup(final_script)
            
            # 5. METRICS
            word_count = len(final_script.split())
            
            result = {
                "status": "success",
                "script": final_script,
                "word_count": word_count,
                "target_words": target_words,
                "pattern_used": {
                    "video_id": pattern.video_id,
                    "original_niche": pattern.niche_original,
                    "performance_score": pattern.performance_score
                },
                "generation_metadata": {
                    "user_niche": user_niche,
                    "topic": topic,
                    "hook_style": hook_style,
                    "aviation_contamination": aviation_terms
                }
            }
            
            logger.info(f"Roteiro gerado com sucesso: {word_count} palavras")
            return result
            
        except Exception as e:
            logger.error(f"Erro na geração de roteiro: {e}")
            raise Exception(f"Falha na geração: {e}")
    
    def _select_best_pattern(self, target_words: Optional[int] = None) -> Optional[OutlierPattern]:
        """
        Seleciona o melhor padrão do banco baseado em critérios
        """
        query = self.db.query(OutlierPattern)
        
        # Se tem target_words, busca padrão com contagem próxima
        if target_words:
            query = query.filter(
                OutlierPattern.word_count.between(
                    target_words * 0.7, 
                    target_words * 1.3
                )
            )
        
        # Prioriza padrões com maior performance_score
        pattern = query.order_by(
            OutlierPattern.performance_score.desc(),
            func.random()
        ).first()
        
        return pattern
    
    def _sanitize_script_output(self, text: str) -> str:
        """
        Remove clichês e introduções "suaves" do roteiro
        Garante Cold Reading desde a primeira palavra
        """
        if not text:
            return text
        
        # Padrões de clichês YouTube
        patterns_to_remove = [
            r"^Olá\s+pessoal[,\!\.\s]*",
            r"^Oi\s+pessoal[,\!\.\s]*",
            r"^Fala\s+aí\s+pessoal[,\!\.\s]*",
            r"^E\s+aí\s+pessoal[,\!\.\s]*",
            r"^Olá\s+galera[,\!\.\s]*",
            r"^Oi\s+galera[,\!\.\s]*",
            r"^Seja\s+bem-vindo[,\!\.\s]*",
            r"^Seja\s+bem-vinda[,\!\.\s]*",
            r"^Seja\s+bem-vindo\s+ao\s+canal[,\!\.\s]*",
            r"^No\s+vídeo\s+de\s+hoje[,\!\.\s]*",
            r"^Neste\s+vídeo[,\!\.\s]*",
            r"^Aqui\s+está\s+o\s+roteiro[,\!\.\s]*",
            r"^Com\s+certeza[,\!\.\s]*",
            r"^Roteiro\s+final[,\!\.\s]*",
            r"^\[GANCHO\][,\!\:\s]*",
            r"^\[SCRIPT\][,\!\:\s]*",
            r"^\[FINAL\][,\!\:\s]*",
        ]
        
        clean_text = text.strip()
        
        # Remove frases completas que começam com clichês
        sentence_patterns = [
            r"^No\s+vídeo\s+de\s+hoje.*?[\.!\?]\s*",
            r"^Neste\s+vídeo.*?[\.!\?]\s*",
            r"^Aqui\s+está\s+o\s+roteiro.*?[\.!\?]\s*",
            r"^Com\s+certeza.*?[\.!\?]\s*",
        ]
        
        for pattern in patterns_to_remove + sentence_patterns:
            clean_text = re.sub(pattern, "", clean_text, flags=re.IGNORECASE | re.DOTALL).strip()
        
        # Remove pontuação no início
        clean_text = re.sub(r"^[,\.\!\?\s]+", "", clean_text).strip()
        
        # Capitaliza primeira letra
        if clean_text:
            clean_text = clean_text[0].upper() + clean_text[1:] if len(clean_text) > 1 else clean_text.upper()
        
        return clean_text
    
    def _check_aviation_contamination(self, text: str) -> list:
        """
        Verifica contaminação por termos de aviação
        """
        aviation_terms = [
            "avião", "aviões", "pilot", "piloto", "pilotos",
            "decolar", "decolagem", "pista", "hangar",
            "cockpit", "voo", "voos", "altitude", "jato",
            "aeronave", "câmera", "filmagem", "youtube"
        ]
        
        found = []
        text_lower = text.lower()
        
        for term in aviation_terms:
            if term in text_lower:
                found.append(term)
        
        return found
    
    def _emergency_cleanup(self, text: str) -> str:
        """
        Limpeza de emergência para remover contaminação detectada
        """
        # Substituições de emergência
        emergency_replacements = {
            r"\bavião\b": "sistema",
            r"\bpiloto\b": "profissional",
            r"\bdecolar\b": "escalar",
            r"\bpista\b": "caminho",
            r"\bhangar\b": "base",
            r"\bcockpit\b": "controle",
            r"\bvoo\b": "execução",
            r"\bcâmera\b": "ferramenta"
        }
        
        clean_text = text
        for pattern, replacement in emergency_replacements.items():
            clean_text = re.sub(pattern, replacement, clean_text, flags=re.IGNORECASE)
        
        return clean_text
