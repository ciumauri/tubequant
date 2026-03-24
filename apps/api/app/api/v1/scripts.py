from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import Optional, Dict, Any
from app.core.database import get_db
from app.use_cases.generate_script import GenerateScriptUseCase
from app.use_cases.ingest_outlier import IngestOutlierUseCase
from app.api.auth import get_current_user
from app.models.user import User
from pydantic import BaseModel

router = APIRouter(prefix="/api/v1/scripts", tags=["scripts-deterministic"])


class ScriptRequest(BaseModel):
    niche: str
    topic: str
    hook_style: str
    target_words: Optional[int] = None


class OutlierRequest(BaseModel):
    video_url: str
    original_niche: str
    performance_score: Optional[float] = 0.0


@router.post("/generate-script", response_model=Dict[str, Any])
async def generate_script(
    request: ScriptRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Gera roteiro determinístico usando padrões do banco de outliers."""
    try:
        use_case = GenerateScriptUseCase(db=db, user_id=str(current_user.id))
        return use_case.execute(
            user_niche=request.niche,
            topic=request.topic,
            hook_style=request.hook_style,
            target_words=request.target_words,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro na geração do roteiro: {e}")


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
