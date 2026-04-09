#!/usr/bin/env python3
"""
Adapter para integrar Outlier Expert System com formato atual da API
Converte input do sistema atual para o formato esperado pelo outlier expert
"""

from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Dict, Any, Optional

from app.core.database import get_db
from app.services.outlier_expert_system import OutlierExpertSystem
from app.services.llm_gateway import LLMGateway
from app.use_cases.generate_outlier_script import GenerateOutlierScriptUseCase

router = APIRouter(prefix="/outlier-script", tags=["outlier-script"])


class ContentPlanRequest(BaseModel):
    """Modelo do input atual da API"""
    hook_style: str
    max_words: int
    reference_video_id: str
    reference_video_title: str
    video_index: int


class OutlierScriptResponse(BaseModel):
    """Resposta com roteiro gerado pelo outlier expert"""
    success: bool
    script: Optional[str] = None
    session_id: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


def extract_topic_from_title(title: str) -> str:
    """
    Extrai tópico principal do título do vídeo
    Converte títulos complexos em tópicos simples para o outlier system
    """
    title_lower = title.lower()
    
    # Mapeamento de padrões para tópicos
    topic_patterns = {
        # Finanças
        "riqueza": "construção de riqueza",
        "investir": "investimentos",
        "dinheiro": "finanças pessoais",
        "milionario": "como ficar rico",
        "financeiro": "educação financeira",
        
        # Negócios
        "negócio": "empreendedorismo",
        "empresa": "como montar negócio",
        "vender": "vendas online",
        
        # Marketing
        "marketing": "marketing digital",
        "vendas": "estratégias de vendas",
        
        # Tecnologia
        "inteligência": "inteligência artificial",
        "software": "desenvolvimento",
        
        # Pessoal
        "produtividade": "gestão do tempo",
        "hábito": "desenvolvimento pessoal"
    }
    
    # Procura padrões no título
    for pattern, topic in topic_patterns.items():
        if pattern in title_lower:
            return topic
    
    # Se não encontrar, extrai palavras-chave
    import re
    words = re.findall(r'\b\w+\b', title_lower)
    
    # Remove palavras comuns
    stop_words = {'como', 'para', 'de', 'da', 'do', 'em', 'com', 'um', 'uma', 'o', 'a', 'os', 'as'}
    keywords = [w for w in words if w not in stop_words and len(w) > 3]
    
    if keywords:
        return f"{' '.join(keywords[:3])}"  # Primeiras 3 palavras-chave
    
    return "geral"


@router.post("/generate-from-content-plan", response_model=OutlierScriptResponse)
async def generate_script_from_content_plan(
    request: ContentPlanRequest,
    db: Session = Depends(get_db)
):
    """
    Gera roteiro usando Outlier Expert System a partir do formato atual
    """
    try:
        # 1. Extrair tópico do título
        topic = extract_topic_from_title(request.reference_video_title)
        
        # 2. Inicializar sistema outlier
        llm_gateway = LLMGateway()
        outlier_system = OutlierExpertSystem(llm_gateway=llm_gateway)
        
        # 3. Gerar roteiro completo
        result = outlier_system.generate_complete_script(topic)
        
        if result["status"] == "success":
            return OutlierScriptResponse(
                success=True,
                script=result["script"],
                metadata={
                    "topic": topic,
                    "original_title": request.reference_video_title,
                    "word_count": result["metadata"]["word_count"],
                    "validation": result["validation"],
                    "outlier": result["outlier"],
                    "titles": result["titles"],
                    "hook": result["hook"],
                    "outline": result["outline"]
                }
            )
        else:
            return OutlierScriptResponse(
                success=False,
                error=f"Falha na geração: {result.get('error', 'Erro desconhecido')}"
            )
            
    except Exception as e:
        return OutlierScriptResponse(
            success=False,
            error=f"Erro interno: {str(e)}"
        )


@router.post("/generate-with-session", response_model=OutlierScriptResponse)
async def generate_script_with_session(
    request: ContentPlanRequest,
    session_id: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """
    Gera roteiro com sessão persistente (para retries e continuação)
    """
    try:
        # Extrair tópico
        topic = extract_topic_from_title(request.reference_video_title)
        
        # Usar caso de uso com memória
        use_case = GenerateOutlierScriptUseCase(db=db, user_id="api-user")
        
        result = use_case.execute(
            topic=topic,
            session_id=session_id
        )
        
        if result["status"] in ["success", "resumed"]:
            return OutlierScriptResponse(
                success=True,
                script=result["generation"]["script"],
                session_id=result["session_id"],
                metadata={
                    "topic": topic,
                    "original_title": request.reference_video_title,
                    "word_count": result["generation"]["metadata"]["word_count"],
                    "validation_score": result["metadata"]["validation_score"],
                    "is_publishable": result["metadata"]["is_publishable"],
                    "outlier": result["generation"]["outlier"],
                    "method": "outlier_expert_with_memory"
                }
            )
        else:
            return OutlierScriptResponse(
                success=False,
                error=f"Falha: {result.get('error', 'Erro desconhecido')}"
            )
            
    except Exception as e:
        return OutlierScriptResponse(
            success=False,
            error=f"Erro interno: {str(e)}"
        )


@router.get("/session/{session_id}")
async def get_session_status(
    session_id: str,
    db: Session = Depends(get_db)
):
    """Obtém status da sessão de geração"""
    try:
        use_case = GenerateOutlierScriptUseCase(db=db, user_id="api-user")
        status = use_case.get_session_status(session_id)
        
        if status:
            return status
        else:
            raise HTTPException(status_code=404, detail="Sessão não encontrada")
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro: {str(e)}")


@router.post("/session/{session_id}/retry")
async def retry_session(
    session_id: str,
    db: Session = Depends(get_db)
):
    """Retenta geração de sessão falha"""
    try:
        use_case = GenerateOutlierScriptUseCase(db=db, user_id="api-user")
        result = use_case.retry_failed_generation(session_id)
        
        if result["status"] == "success":
            return {
                "success": True,
                "session_id": session_id,
                "script": result["generation"]["script"],
                "metadata": result["metadata"]
            }
        else:
            return {
                "success": False,
                "error": result.get("error", "Erro desconhecido")
            }
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro: {str(e)}")


@router.get("/sessions/active")
async def list_active_sessions(db: Session = Depends(get_db)):
    """Lista sessões ativas de geração"""
    try:
        use_case = GenerateOutlierScriptUseCase(db=db, user_id="api-user")
        sessions = use_case.list_active_generations()
        return {
            "active_sessions": sessions,
            "total": len(sessions)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro: {str(e)}")


@router.get("/patterns/summary")
async def get_patterns_summary():
    """Obtém resumo de padrões outliers disponíveis"""
    try:
        from workers.outlier_integration_worker import OutlierIntegrationWorker
        worker = OutlierIntegrationWorker()
        summary = worker.get_outlier_patterns_summary()
        return summary
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro: {str(e)}")
