import logging
from typing import Optional
from sqlalchemy.orm import Session
from app.services.transcription import TranscriptionEngine
from app.services.llm_gateway import LLMGateway
from app.models.outlier import OutlierPattern
import json

logger = logging.getLogger(__name__)


class IngestOutlierUseCase:
    """
    Caso de uso para ingestão de outliers - transforma vídeos em padrões determinísticos.

    Requer user_id para que o LLMGateway resolva as chaves de API do usuário (BYOK).
    """

    def __init__(self, db: Session, user_id: str, llm_gateway: Optional[LLMGateway] = None):
        self.db = db
        self.user_id = user_id
        self.transcriber = TranscriptionEngine()
        self.llm_gateway = llm_gateway or LLMGateway(db=db, user_id=user_id)

    def execute(self, video_url: str, original_niche: str, performance_score: float = 0.0) -> dict:
        """
        Processa um vídeo outlier: transcreve -> neutraliza -> salva no banco
        
        Args:
            video_url: URL do YouTube
            original_niche: Nicho original do vídeo (ex: "Aviação", "Cinema")
            performance_score: Score de performance (views/likes) opcional
            
        Returns:
            dict com resultado do processamento
        """
        try:
            # 1. TRANSCRIÇÃO
            logger.info(f"Transcrevendo vídeo: {video_url}")
            raw_transcript = self.transcriber.get_transcript(video_url)
            
            if not raw_transcript or len(raw_transcript.strip()) < 100:
                raise Exception("Transcrição muito curta ou vazia")
            
            # 2. NEUTRALIZAÇÃO
            logger.info(f"Neutralizando transcrição do nicho: {original_niche}")
            neutral_structure = self.llm_gateway.neutralize_transcript(
                raw_transcript, 
                original_niche
            )
            
            # 3. EXTRAÇÃO DO FLUXO LÓGICO
            logical_flow = self._extract_logical_flow(neutral_structure)
            
            # 4. SALVAMENTO NO BANCO
            logger.info("Salvando padrão no banco de dados")
            
            # Verifica se já existe
            existing = self.db.query(OutlierPattern).filter_by(video_id=video_url).first()
            if existing:
                logger.warning(f"Vídeo {video_url} já existe no banco. Atualizando...")
                existing.structure_neutral = neutral_structure
                existing.logical_flow = json.dumps(logical_flow)
                existing.word_count = len(neutral_structure.split())
                existing.performance_score = performance_score
                pattern = existing
            else:
                pattern = OutlierPattern(
                    video_id=video_url,
                    niche_original=original_niche,
                    structure_neutral=neutral_structure,
                    logical_flow=json.dumps(logical_flow),
                    word_count=len(neutral_structure.split()),
                    performance_score=performance_score
                )
                self.db.add(pattern)
            
            self.db.commit()
            
            logger.info(f"Outlier processado com sucesso: {pattern}")
            
            return {
                "status": "success",
                "pattern_id": pattern.id,
                "video_id": pattern.video_id,
                "word_count": pattern.word_count,
                "original_niche": pattern.niche_original,
                "neutral_preview": neutral_structure[:200] + "..." if len(neutral_structure) > 200 else neutral_structure
            }
            
        except Exception as e:
            logger.error(f"Erro ao processar outlier {video_url}: {e}")
            self.db.rollback()
            raise Exception(f"Falha na ingestão do outlier: {e}")
    
    def _extract_logical_flow(self, neutral_structure: str) -> list:
        """
        Extrai fluxo lógico do esqueleto neutralizado
        Identifica padrões: HOOK -> PROBLEM -> PROOF -> CTA
        """
        flow = []
        sentences = neutral_structure.split('.')
        
        for i, sentence in enumerate(sentences):
            sentence = sentence.strip()
            if not sentence:
                continue
                
            # Identifica tipo de sentença pelos placeholders
            if i == 0 or "gancho" in sentence.lower():
                flow.append("HOOK")
            elif "{{ERRO}}" in sentence or "problema" in sentence.lower():
                flow.append("PROBLEM")
            elif "{{PROVA}}" in sentence or "{{VALOR}}" in sentence:
                flow.append("PROOF")
            elif "cta" in sentence.lower() or "ação" in sentence.lower():
                flow.append("CTA")
            else:
                flow.append("CONTENT")
        
        return flow[:10]  # Limita a 10 elementos
    
    def list_patterns(self, limit: int = 10) -> list:
        """Lista padrões disponíveis no banco"""
        patterns = self.db.query(OutlierPattern).limit(limit).all()
        return [
            {
                "id": p.id,
                "video_id": p.video_id,
                "niche_original": p.niche_original,
                "word_count": p.word_count,
                "performance_score": p.performance_score,
                "created_at": p.created_at.isoformat()
            }
            for p in patterns
        ]
