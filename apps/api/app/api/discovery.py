"""
API endpoints para descoberta e análise de canais globais.
"""
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, get_db
from app.models.user import User
from app.pro.application.use_cases import (
    SearchChannelsUseCase,
    GetTrendingChannelsUseCase,
    AnalyzeChannelUseCase,
    GetChannelRecommendationsUseCase,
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
        use_case = SearchChannelsUseCase(db)
        return await use_case.execute(
            user=current_user,
            q=q,
            max_results=max_results,
            min_subscribers=min_subscribers,
            max_subscribers=max_subscribers,
            country=country,
        )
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
        use_case = GetTrendingChannelsUseCase(db)
        return await use_case.execute(
            user=current_user,
            category_id=category_id,
            country=country,
            max_results=max_results,
        )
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
        use_case = AnalyzeChannelUseCase(db)
        analysis = await use_case.execute(user=current_user, channel_id=channel_id)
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
        use_case = GetChannelRecommendationsUseCase(db)
        return await use_case.execute(
            user=current_user,
            niche=niche,
            min_subscribers=min_subscribers,
            max_subscribers=max_subscribers,
            country=country,
            top_n=10,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
