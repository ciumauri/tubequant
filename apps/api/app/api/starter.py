"""API endpoints para Starter AI - recomendações e planos de conteúdo."""
import logging
from fastapi import APIRouter, Depends, HTTPException, Query, Body, status
from typing import List, Optional
from datetime import datetime

logger = logging.getLogger(__name__)

from app.api.dependencies import get_current_user
from app.models.user import User
from app.schemas.starter import (
    NicheWithScore, SubnicheWithScore, VideoFormat,
    RecommendationRequest, RecommendationResponse,
    ContentPlanGenerationRequest, ContentPlanGenerationResponse,
    ContentPlanStatusResponse,
    ProgressUpdateRequest, ProgressUpdateResponse,
    NichesResponse, SubnichesResponse, VideoFormatsResponse, ContentPlansResponse,
    NicheScoreResponse, TopOutlierVideo, TopOutliersResponse,
)
from app.services.starter_service import StarterService
from app.core.database import get_db
from app.repositories.video_repository import VideoRepository
from sqlalchemy.orm import Session

router = APIRouter(prefix="/api/starter", tags=["starter"])


@router.get("/niches", response_model=NichesResponse)
def get_niches(
    limit: int = Query(20, ge=1, le=100),
    sort_by: str = Query("score", regex="^(score|growth|monetization|competition)$"),
    order: str = Query("desc", regex="^(asc|desc)$"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Lista nichos disponíveis com seus scores de oportunidade.
    
    - **limit**: número máximo de nichos retornados
    - **sort_by**: campo de ordenação (score, growth, monetization, competition)
    - **order**: ordem (asc, desc)
    """
    service = StarterService(db)
    
    # Obter nichos com scores
    niche_scores = service.niche_score_repo.get_all_latest()
    niches_with_score = []
    
    for score in niche_scores:
        niche = service.niche_repo.get_by_id(score.niche_id)
        if niche:
            niche_with_score = NicheWithScore(
                id=niche.id,
                name=niche.name,
                category=niche.category,
                description=niche.description,
                created_at=niche.created_at,
                score=score.score,
                competition_score=score.competition_score,
                growth_score=score.growth_score,
                monetization_score=score.monetization_score,
                outlier_rate=score.outlier_rate,
                avg_vph=score.avg_vph,
                score_calculated_at=score.calculated_at
            )
            niches_with_score.append(niche_with_score)
    
    # Aplicar ordenação
    if sort_by == "score":
        niches_with_score.sort(key=lambda x: x.score or 0, reverse=(order == "desc"))
    elif sort_by == "growth":
        niches_with_score.sort(key=lambda x: x.growth_score or 0, reverse=(order == "desc"))
    elif sort_by == "monetization":
        niches_with_score.sort(key=lambda x: x.monetization_score or 0, reverse=(order == "desc"))
    elif sort_by == "competition":
        niches_with_score.sort(key=lambda x: x.competition_score or 100, reverse=(order != "desc"))
    
    return NichesResponse(
        niches=niches_with_score[:limit],
        total=len(niches_with_score)
    )


@router.get("/niches/{niche_id}", response_model=NicheWithScore)
def get_niche_by_id(
    niche_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retorna um nicho pelo ID com seu score mais recente."""
    service = StarterService(db)
    niche = service.niche_repo.get_by_id(niche_id)
    if not niche:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Niche not found")
    score = service.niche_score_repo.get_latest_by_niche_id(niche_id)
    return NicheWithScore(
        id=niche.id,
        name=niche.name,
        category=niche.category,
        description=niche.description,
        created_at=niche.created_at,
        score=score.score if score else None,
        competition_score=score.competition_score if score else None,
        growth_score=score.growth_score if score else None,
        monetization_score=score.monetization_score if score else None,
        outlier_rate=score.outlier_rate if score else None,
        avg_vph=score.avg_vph if score else None,
        score_calculated_at=score.calculated_at if score else None,
    )


@router.get("/niches/{niche_id}/score", response_model=NicheScoreResponse)
def get_niche_score(
    niche_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retorna o score de oportunidade mais recente de um nicho."""
    service = StarterService(db)
    niche = service.niche_repo.get_by_id(niche_id)
    if not niche:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Niche not found")
    score = service.niche_score_repo.get_latest_by_niche_id(niche_id)
    if not score:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No score calculated for this niche yet")
    return NicheScoreResponse(
        niche_id=score.niche_id,
        score=score.score,
        competition_score=score.competition_score,
        growth_score=score.growth_score,
        monetization_score=score.monetization_score,
        outlier_rate=score.outlier_rate,
        avg_vph=score.avg_vph,
        calculated_at=score.calculated_at,
    )


@router.get("/niches/{niche_id}/subniches", response_model=SubnichesResponse)
def get_niche_subniches(
    niche_id: int,
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Lista subnichos de um nicho específico com seus scores.
    """
    service = StarterService(db)
    
    # Verificar se o nicho existe
    niche = service.niche_repo.get_by_id(niche_id)
    if not niche:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Niche with id {niche_id} not found"
        )
    
    subniches_with_score = service.get_niche_subniches(niche_id)
    
    return SubnichesResponse(
        subniches=subniches_with_score[:limit],
        total=len(subniches_with_score)
    )


@router.get("/subniches/{subniche_id}/formats", response_model=VideoFormatsResponse)
def get_subniche_formats(
    subniche_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Lista formatos de vídeo recomendados para um subnicho.
    """
    service = StarterService(db)
    subniche = service.subniche_repo.get_by_id(subniche_id)
    if not subniche:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subniche not found")
    formats = service.get_subniche_formats(subniche_id)
    return VideoFormatsResponse(formats=formats, total=len(formats))


@router.get("/subniches/{subniche_id}/top-outliers", response_model=TopOutliersResponse)
def get_subniche_top_outliers(
    subniche_id: int,
    limit: int = Query(20, ge=1, le=50),
    days: int = Query(30, ge=7, le=90),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Retorna vídeos outlier recentes como exemplos de sucesso.
    (Por enquanto lista outliers globais; filtro por subnicho virá com classificação de vídeos.)
    """
    service = StarterService(db)
    subniche = service.subniche_repo.get_by_id(subniche_id)
    if not subniche:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subniche not found")
    video_repo = VideoRepository(db)
    videos = video_repo.get_recent_outliers(limit=limit, days=days)
    outliers = [
        TopOutlierVideo(
            id=v.id,
            title=v.title,
            channel_id=v.channel_id,
            last_vph=v.last_vph,
            total_views=v.total_views,
            published_at=v.published_at,
            thumbnail_url=v.thumbnail_url,
        )
        for v in videos
    ]
    return TopOutliersResponse(outliers=outliers, total=len(outliers))


@router.get("/recommendations", response_model=RecommendationResponse)
def get_recommendations(
    goal: str = Query(..., regex="^(income|personal|business)$"),
    country: Optional[str] = Query(None, min_length=2, max_length=2),
    time_available_hours: Optional[int] = Query(None, ge=1, le=168),
    limit: int = Query(10, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Retorna nichos e subnichos recomendados baseado nos filtros.
    
    - **goal**: objetivo principal (income, personal, business)
    - **country**: código do país (ex: BR, US)
    - **time_available_hours**: horas disponíveis por semana
    - **limit**: número máximo de resultados
    """
    service = StarterService(db)
    
    niches, subniches = service.get_recommendations(
        goal=goal,
        country=country,
        time_available_hours=time_available_hours
    )
    
    filters_applied = {
        "goal": goal,
        "country": country,
        "time_available_hours": time_available_hours
    }
    filters_applied = {k: v for k, v in filters_applied.items() if v is not None}
    
    return RecommendationResponse(
        niches=niches[:limit],
        subniches=subniches[:limit],
        total_results=len(niches) + len(subniches),
        filters_applied=filters_applied
    )


@router.post("/content-plan", response_model=ContentPlanGenerationResponse)
def generate_content_plan(
    request: ContentPlanGenerationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Gera um plano de conteúdo personalizado baseado no nicho/subnicho e perfil do usuário.
    
    - **niche_id**: ID do nicho escolhido
    - **subniche_id**: ID do subnicho (opcional)
    - **period_days**: duração do plano (7-90 dias)
    - **goal**: objetivo principal (opcional)
    - **time_available_hours**: tempo disponível (opcional)
    """
    service = StarterService(db)
    
    try:
        response = service.generate_content_plan(request, current_user.id)
        return response
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    # Remove generic exception handler to see detailed errors


@router.get("/content-plan/status", response_model=ContentPlanStatusResponse)
def get_content_plan_status(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Status para fluxo Caso A/B/C: usuário tem sessão (nicho)? tem plano?
    Frontend usa para decidir: mostrar "Ir para Starter AI" ou formulário Gerar ou plano ativo.
    """
    service = StarterService(db)
    status_data = service.get_content_plan_status(current_user.id)
    return ContentPlanStatusResponse(**status_data)


@router.get("/content-plan", response_model=ContentPlansResponse)
def get_user_content_plans(
    limit: int = Query(10, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Lista todos os planos de conteúdo do usuário.
    """
    try:
        service = StarterService(db)
        plans = service.get_user_plans(current_user.id)
        return ContentPlansResponse(
            plans=plans[:limit],
            total=len(plans)
        )
    except Exception as e:
        import logging
        logging.getLogger(__name__).exception("get_user_content_plans failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao listar planos: {str(e)}",
        )


@router.get("/content-plan/{plan_id}")
def get_content_plan(
    plan_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Retorna detalhes de um plano de conteúdo específico.
    """
    service = StarterService(db)
    
    # Verificar se o plano existe e pertence ao usuário
    plan = service.content_plan_repo.get_by_id(plan_id)
    if not plan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Content plan not found"
        )
    
    # Comparar UUIDs corretamente - ambos devem ser UUID ou ambos strings
    plan_user_id_str = str(plan.user_id) if plan.user_id else None
    current_user_id_str = str(current_user.id) if current_user.id else None
    if plan_user_id_str != current_user_id_str:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied to this content plan"
        )
    
    # Obter progresso
    progress_list, completion_rate = service.get_plan_progress(current_user.id, plan_id)
    
    return {
        "plan": plan,
        "progress": progress_list,
        "completion_rate": completion_rate
    }


@router.patch("/content-plan/{plan_id}/progress", response_model=ProgressUpdateResponse)
def update_plan_progress(
    plan_id: str,
    request: ProgressUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Atualiza o progresso do usuário em um plano de conteúdo.
    
    - **step**: identificador do passo/marco
    - **status**: novo status (pending, completed, skipped)
    """
    service = StarterService(db)
    
    # Verificar se o plano existe e pertence ao usuário
    plan = service.content_plan_repo.get_by_id(plan_id)
    if not plan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Content plan not found"
        )
    
    # Comparar UUIDs corretamente - ambos devem ser UUID ou ambos strings
    plan_user_id_str = str(plan.user_id) if plan.user_id else None
    current_user_id_str = str(current_user.id) if current_user.id else None
    if plan_user_id_str != current_user_id_str:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied to this content plan"
        )
    
    try:
        completion_rate = service.update_progress(
            current_user.id, plan_id, request.step, request.status
        )
        
        # Obter próximo passo pendente
        progress_list, _ = service.get_plan_progress(current_user.id, plan_id)
        next_step = None
        for progress in progress_list:
            if progress.status == "pending":
                next_step = progress.step
                break
        
        # Obter o progresso atualizado
        updated_progress = None
        for progress in progress_list:
            if progress.step == request.step:
                updated_progress = progress
                break
        
        # Se updated_progress for None, criar um novo progresso
        if updated_progress is None:
            from app.models.niche import UserProgress
            import uuid
            # Converter plan_id para UUID se necessário
            plan_id_uuid = uuid.UUID(plan_id) if isinstance(plan_id, str) else plan_id
            updated_progress = UserProgress(
                user_id=current_user.id,
                plan_id=plan_id_uuid,
                step=request.step,
                status=request.status
            )
            service.db.add(updated_progress)
            service.db.commit()
        
        return ProgressUpdateResponse(
            progress=updated_progress,
            completion_rate=completion_rate,
            next_step=next_step
        )
        
    except Exception as e:
        logger.exception(f"Error updating plan progress: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update progress: {str(e)}"
        )


@router.get("/content-plan/{plan_id}/progress")
def get_plan_progress(
    plan_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Retorna o progresso detalhado de um plano de conteúdo.
    """
    service = StarterService(db)
    
    # Verificar se o plano existe e pertence ao usuário
    plan = service.content_plan_repo.get_by_id(plan_id)
    if not plan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Content plan not found"
        )
    
    # Comparar UUIDs corretamente - ambos devem ser UUID ou ambos strings
    plan_user_id_str = str(plan.user_id) if plan.user_id else None
    current_user_id_str = str(current_user.id) if current_user.id else None
    if plan_user_id_str != current_user_id_str:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied to this content plan"
        )
    
    progress_list, completion_rate = service.get_plan_progress(current_user.id, plan_id)
    
    return {
        "progress": progress_list,
        "completion_rate": completion_rate,
        "total_steps": len(progress_list),
        "completed_steps": len([p for p in progress_list if p.status == "completed"]),
        "pending_steps": len([p for p in progress_list if p.status == "pending"]),
        "skipped_steps": len([p for p in progress_list if p.status == "skipped"])
    }


@router.post("/content-plan/{plan_id}/days/{day_number}/variation")
def generate_day_variation(
    plan_id: str,
    day_number: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Gera uma nova versão (título, hook, script, CTA) para o dia do plano.
    Retorno: newTitle, newHook, newScript (array), newCta. Front pode copiar ou exibir.
    """
    if day_number < 1 or day_number > 30:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="day_number must be 1-30")
    service = StarterService(db)
    result = service.generate_day_variation(current_user.id, plan_id, day_number)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Plan or day not found"
        )
    return result


@router.delete("/content-plan/{plan_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_content_plan(
    plan_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Exclui um plano de conteúdo. Só o dono pode excluir.
    """
    service = StarterService(db)
    plan = service.content_plan_repo.get_by_id(plan_id)
    if not plan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Content plan not found"
        )
    # Comparar UUIDs corretamente - ambos devem ser UUID ou ambos strings
    plan_user_id_str = str(plan.user_id) if plan.user_id else None
    current_user_id_str = str(current_user.id) if current_user.id else None
    if plan_user_id_str != current_user_id_str:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied to this content plan"
        )
    service.content_plan_repo.delete(plan)
    return None


@router.post("/classify/batch")
def batch_classify_videos(
    video_ids: List[str] = Body(..., embed=True),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Classifica múltiplos vídeos em batch.
    
    Retorna um dicionário com video_id -> (niche_id, subniche_id).
    """
    if len(video_ids) > 100:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Maximum 100 videos per batch"
        )
    
    service = StarterService(db)
    results = service.batch_classify_videos(video_ids)
    
    return {
        "results": results,
        "total_videos": len(video_ids),
        "classified_count": len([r for r in results.values() if r[0] is not None]),
        "processed_at": datetime.utcnow().isoformat()
    }


@router.post("/classify/{video_id}")
def classify_video(
    video_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Classifica um vídeo em niche e subnicho.
    
    Retorna os IDs do niche e subnicho classificados.
    """
    try:
        service = StarterService(db)
        niche_id, subniche_id = service.classify_video(video_id)
        
        return {
            "video_id": video_id,
            "niche_id": niche_id,
            "subniche_id": subniche_id,
            "classified_at": datetime.utcnow().isoformat()
        }
    except Exception as e:
        logger.exception(f"Error classifying video {video_id}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao classificar vídeo: {str(e)}"
        )
    if len(video_ids) > 100:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Maximum 100 videos per batch"
        )
    
    service = StarterService(db)
    results = service.batch_classify_videos(video_ids)
    
    return {
        "results": results,
        "total_videos": len(video_ids),
        "classified_count": len([r for r in results.values() if r[0] is not None]),
        "processed_at": datetime.utcnow().isoformat()
    }


@router.get("/classifier/stats")
def get_classifier_stats(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Retorna estatísticas do classificador de nichos.
    """
    service = StarterService(db)
    stats = service.get_classifier_stats()
    
    return {
        "stats": stats,
        "retrieved_at": datetime.utcnow().isoformat()
    }


@router.get("/cache/stats")
def get_cache_stats(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Retorna estatísticas do cache de recomendações.
    """
    service = StarterService(db)
    stats = service.cache.get_cache_stats()
    
    return {
        "cache_stats": stats,
        "retrieved_at": datetime.utcnow().isoformat()
    }


@router.post("/cache/clear")
def clear_cache(
    pattern: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Limpa o cache de recomendações.
    
    Args:
        pattern: Padrão específico para limpar (opcional). Se None, limpa tudo.
    """
    service = StarterService(db)
    
    if pattern:
        cleared_count = service.cache.cache.clear_pattern(pattern)
        message = f"Cache cleared for pattern: {pattern}"
    else:
        # Limpar todo cache de recomendações
        cleared_count = service.cache.invalidate_recommendations_cache()
        message = "All recommendation cache cleared"
    
    return {
        "message": message,
        "cleared_keys": cleared_count,
        "cleared_at": datetime.utcnow().isoformat()
    }


@router.post("/generate-script")
def generate_video_script(
    niche: str = Query(..., description="Video niche"),
    subniche: str = Query(..., description="Video subniche"),
    duration_minutes: int = Query(default=10, description="Target duration in minutes"),
    style: str = Query(default="educational", description="Video style"),
    provider: Optional[str] = Query(None, description="LLM provider to use"),
    model: Optional[str] = Query(None, description="LLM model to use"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Gera script para vídeo usando LLM configurada do usuário.
    """
    try:
        service = StarterService(db)
        result = service.generate_video_script(
            user_id=str(current_user.id),
            niche=niche,
            subniche=subniche,
            duration_minutes=duration_minutes,
            style=style,
            provider=provider,
            model=model
        )
        
        return {
            "success": True,
            "data": result,
            "generated_at": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error generating script: {str(e)}"
        )


@router.post("/generate-titles")
def generate_video_titles(
    topic: str = Query(..., description="Video topic"),
    niche: str = Query(..., description="Video niche"),
    count: int = Query(default=5, ge=1, le=20, description="Number of titles to generate"),
    provider: Optional[str] = Query(None, description="LLM provider to use"),
    model: Optional[str] = Query(None, description="LLM model to use"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Gera títulos para vídeo usando LLM configurada do usuário.
    """
    try:
        service = StarterService(db)
        result = service.generate_video_titles(
            user_id=str(current_user.id),
            topic=topic,
            niche=niche,
            count=count,
            provider=provider,
            model=model
        )
        
        return {
            "success": True,
            "data": result,
            "generated_at": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error generating titles: {str(e)}"
        )


@router.post("/generate-ideas")
def generate_content_ideas(
    niche: str = Query(..., description="Content niche"),
    subniche: str = Query(..., description="Content subniche"),
    count: int = Query(default=10, ge=1, le=30, description="Number of ideas to generate"),
    provider: Optional[str] = Query(None, description="LLM provider to use"),
    model: Optional[str] = Query(None, description="LLM model to use"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Gera ideias de conteúdo usando LLM configurada do usuário.
    """
    try:
        service = StarterService(db)
        result = service.generate_content_ideas(
            user_id=str(current_user.id),
            niche=niche,
            subniche=subniche,
            count=count,
            provider=provider,
            model=model
        )
        
        return {
            "success": True,
            "data": result,
            "generated_at": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error generating ideas: {str(e)}"
        )


@router.get("/llm-configs")
def get_llm_configs(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Retorna configurações LLM do usuário.
    """
    try:
        service = StarterService(db)
        configs = service.get_user_llm_configs(str(current_user.id))
        
        return {
            "configs": configs,
            "total": len(configs),
            "retrieved_at": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error fetching LLM configs: {str(e)}"
        )


@router.get("/llm-usage")
def get_llm_usage_stats(
    days: int = Query(default=30, ge=1, le=365, description="Period in days"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Retorna estatísticas de uso das LLMs do usuário.
    """
    try:
        service = StarterService(db)
        stats = service.get_llm_usage_stats(str(current_user.id), days)
        
        return {
            "stats": stats,
            "retrieved_at": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error fetching LLM usage stats: {str(e)}"
        )
