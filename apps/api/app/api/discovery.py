"""
API endpoints para descoberta e análise de canais globais.
"""
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, get_db
from app.models.user import User
from app.utils.youtube_api import validate_user_youtube_api_key
from app.services.channel_discovery import (
    search_channels_by_keyword,
    get_trending_channels,
    analyze_channel_performance,
)

router = APIRouter(prefix="/api/discovery")


@router.get("/discovery/search", response_model=List[dict])
async def search_channels(
    q: str = Query(..., description="Palavra-chave para busca"),
    min_subscribers: int = Query(10000, description="Mínimo de inscritos"),
    max_subscribers: Optional[int] = Query(None, description="Máximo de inscritos"),
    country: str = Query("BR", description="Código do país"),
    max_results: int = Query(50, description="Máximo de resultados"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Busca canais globais por palavra-chave.
    Ajuda a descobrir canais performáticos em nichos específicos.
    """
    try:
        api_key = validate_user_youtube_api_key(db, current_user)
        results = await search_channels_by_keyword(
            keyword=q,
            max_results=max_results,
            min_subscribers=min_subscribers,
            max_subscribers=max_subscribers,
            country=country,
            api_key=api_key
        )
        return results
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/discovery/trending", response_model=List[dict])
async def get_trending(
    category_id: Optional[str] = Query(None, description="ID da categoria (opcional)"),
    country: str = Query("BR", description="Código do país"),
    max_results: int = Query(50, description="Máximo de resultados"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Busca canais em alta/trending.
    Útil para descobrir tendências e canais crescendo rapidamente.
    """
    try:
        api_key = validate_user_youtube_api_key(db, current_user)
        results = await get_trending_channels(
            category_id=category_id,
            country=country,
            max_results=max_results,
            api_key=api_key
        )
        return results
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/discovery/analyze/{channel_id}", response_model=dict)
async def analyze_channel(
    channel_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Análise detalhada do desempenho de um canal específico.
    Fornece métricas avançadas para decisão de rastreamento.
    """
    try:
        api_key = validate_user_youtube_api_key(db, current_user)
        analysis = await analyze_channel_performance(channel_id, api_key)
        if not analysis:
            raise HTTPException(status_code=404, detail="Canal não encontrado ou sem vídeos")
        return analysis
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/discovery/niches", response_model=List[dict])
async def get_popular_niches(
    country: str = Query("BR", description="Código do país"),
    current_user: User = Depends(get_current_user),
):
    """
    Retorna nichos populares baseados em categorias do YouTube.
    Ajuda a identificar mercados promissores.
    """
    # Categorias populares no Brasil (baseado em YouTube Data API)
    popular_categories = [
        {"id": "1", "name": "Film & Animation", "description": "Filmes e animação"},
        {"id": "2", "name": "Autos & Vehicles", "description": "Automóveis e veículos"},
        {"id": "10", "name": "Music", "description": "Música"},
        {"id": "15", "name": "Pets & Animals", "description": "Pets e animais"},
        {"id": "17", "name": "Sports", "description": "Esportes"},
        {"id": "19", "name": "Travel & Events", "description": "Viagens e eventos"},
        {"id": "20", "name": "Gaming", "description": "Games"},
        {"id": "22", "name": "People & Blogs", "description": "Pessoas e blogs"},
        {"id": "23", "name": "Comedy", "description": "Comédia"},
        {"id": "24", "name": "Entertainment", "description": "Entretenimento"},
        {"id": "25", "name": "News & Politics", "description": "Notícias e política"},
        {"id": "26", "name": "Howto & Style", "description": "Como fazer e estilo"},
        {"id": "27", "name": "Education", "description": "Educação"},
        {"id": "28", "name": "Science & Technology", "description": "Ciência e tecnologia"},
        {"id": "29", "name": "Nonprofits & Activism", "description": "ONGs e ativismo"},
    ]
    
    return popular_categories


@router.get("/discovery/recommendations", response_model=List[dict])
async def get_channel_recommendations(
    niche: str = Query(..., description="Nicho de interesse"),
    min_subscribers: int = Query(10000, description="Mínimo de inscritos"),
    max_subscribers: Optional[int] = Query(None, description="Máximo de inscritos"),
    country: str = Query("BR", description="Código do país"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Recomendações personalizadas de canais baseadas no nicho.
    Combina busca por palavra-chave com filtros avançados.
    """
    try:
        api_key = validate_user_youtube_api_key(db, current_user)
        # Busca canais no nicho especificado
        results = await search_channels_by_keyword(
            keyword=niche,
            max_results=20,
            min_subscribers=min_subscribers,
            max_subscribers=max_subscribers,
            country=country,
            api_key=api_key
        )
        
        # Adiciona score de recomendação baseado em métricas
        for channel in results:
            # Score baseado em views por inscritos e taxa de engajamento
            views_per_subscriber = channel["total_views"] / channel["subscriber_count"]
            recommendation_score = min(100, (views_per_subscriber * 10))
            
            # Bônus para canais com mais vídeos (consistência)
            if channel["video_count"] > 100:
                recommendation_score += 10
            elif channel["video_count"] > 50:
                recommendation_score += 5
                
            channel["recommendation_score"] = round(recommendation_score, 2)
        
        # Ordena por score de recomendação
        results.sort(key=lambda x: x["recommendation_score"], reverse=True)
        
        return results[:10]  # Top 10 recomendações
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
