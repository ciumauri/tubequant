from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import Optional, Dict, Any
from app.core.database import get_db
from app.use_cases.ingest_outlier import IngestOutlierUseCase
from app.use_cases.generate_outlier_script_expert import GenerateOutlierScriptExpertUseCase
from app.api.auth import get_current_user
from app.models.user import User
from pydantic import BaseModel

router = APIRouter(prefix="/api/v1/scripts", tags=["scripts-deterministic"])


class OutlierRequest(BaseModel):
    video_url: str
    original_niche: str
    performance_score: Optional[float] = 0.0


class GenerateOutlierRequest(BaseModel):
    topic: str
    objective: Optional[str] = "engajar e converter"
    user_niche: Optional[str] = "marketing digital"
    target_words: Optional[int] = 2000
    hook_style: Optional[str] = "contra_intuitivo"
    language: Optional[str] = "en"


@router.post("/ingest-outlier", response_model=Dict[str, Any])
async def ingest_outlier(
    request: OutlierRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Processa um vídeo outlier e adiciona ao banco de padrões."""
    try:
        use_case = IngestOutlierUseCase(db=db, user_id=str(current_user.id))
        return use_case.execute(
            video_url=request.video_url,
            original_niche=request.original_niche,
            performance_score=request.performance_score,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro na ingestão do outlier: {e}")


@router.get("/list-patterns", response_model=Dict[str, Any])
async def list_patterns(
    limit: int = Query(default=10, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Lista padrões disponíveis no banco de dados."""
    try:
        use_case = IngestOutlierUseCase(db=db, user_id=str(current_user.id))
        patterns = use_case.list_patterns(limit)
        return {"status": "success", "count": len(patterns), "patterns": patterns}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro ao listar padrões: {e}")


@router.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "tubequant-script-engine",
        "version": "3.0",
    }


@router.post("/generate-outlier-script-public")
async def generate_outlier_script_public(request: GenerateOutlierRequest):
    """
    Gera roteiro usando Outlier Expert System real (sem autenticação para testes)
    """
    try:
        from app.core.database import SessionLocal
        from app.models.llm_config import UserLLMConfig
        
        db = SessionLocal()
        
        # Buscar usuário com LLM ativo
        llm_config = db.query(UserLLMConfig).filter(UserLLMConfig.is_active == True).first()
        if not llm_config:
            db.close()
            return {
                "success": False,
                "error": "Nenhum usuário com LLM configurado encontrado"
            }
        
        user_id = llm_config.user_id
        
        use_case = GenerateOutlierScriptExpertUseCase(db=db, user_id=user_id)
        
        result = use_case.execute(
            topic=request.topic,
            objective=request.objective or "engajar e converter",
            user_niche=request.user_niche or "marketing digital",
            target_words=request.target_words or 2000,
            hook_style=request.hook_style or "contra_intuitivo",
            language=request.language or "en",
        )
        
        db.close()
        
        return {
            "success": True,
            "topic": request.topic,
            "script": result.get("full_script", ""),
            "outlier": result.get("outlier", ""),
            "titles": result.get("titles", []),
            "hook": result.get("hook", ""),
            "metadata": {
                "word_count": len(result.get("full_script", "").split()),
                "target_words": request.target_words or 2000,
                "generation_method": "outlier_expert_system",
                "sections": result.get("sections", {}),
                "validation": result.get("validation", {})
            }
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": f"Erro: {str(e)}",
            "details": str(e)
        }
