"""
Busca e análise de canais globais via YouTube API.
Ajuda a descobrir nichos e canais performáticos para rastreamento.
"""
from datetime import datetime, timedelta
from typing import List, Dict, Optional

import httpx

from app.core.config import settings

SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"
CHANNELS_URL = "https://www.googleapis.com/youtube/v3/channels"
VIDEOS_URL = "https://www.googleapis.com/youtube/v3/videos"


def _best_thumbnail_url_from_snippet(snippet: dict) -> str:
    """URL do avatar/capa do recurso (channels, etc.): high → medium → default."""
    thumbs = snippet.get("thumbnails") or {}
    for key in ("high", "medium", "default", "standard", "maxres"):
        entry = thumbs.get(key)
        if isinstance(entry, dict):
            url = (entry.get("url") or "").strip()
            if url:
                return url
    return ""


async def search_channels_by_keyword(
    keyword: str,
    max_results: int = 50,
    min_subscribers: int = 10000,
    max_subscribers: Optional[int] = None,
    country: str = "BR",
    api_key: str = None
) -> List[Dict]:
    """
    Busca canais por palavra-chave com filtros de inscritos.
    Retorna lista de canais com métricas básicas.
    """
    api_key = api_key.strip()
    if not api_key or len(api_key) < 10:
        raise ValueError("API key do YouTube não configurada. Configure em Configuração de Dados Híbridos.")

    # 1) search.list para encontrar canais
    search_params = {
        "part": "snippet",
        "q": keyword,
        "type": "channel",
        "order": "relevance",  # ou "viewCount", "subscriberCount"
        "maxResults": min(max_results, 50),
        "regionCode": country,
        "key": api_key,
    }

    async with httpx.AsyncClient(timeout=20.0) as client:
        search_resp = await client.get(SEARCH_URL, params=search_params)
    
    if search_resp.status_code != 200:
        err = search_resp.json().get("error", {})
        raise RuntimeError(f"YouTube search falhou: {err.get('message', search_resp.text)}")

    search_data = search_resp.json()
    items = search_data.get("items") or []
    channel_ids = []
    
    for item in items:
        channel_id = item.get("snippet", {}).get("channelId")
        if channel_id:
            channel_ids.append(channel_id)

    if not channel_ids:
        return []

    # 2) channels.list para obter estatísticas detalhadas
    return await get_channels_details(channel_ids, api_key, min_subscribers, max_subscribers)


async def get_channels_details(
    channel_ids: List[str],
    api_key: str,
    min_subscribers: int = 10000,
    max_subscribers: Optional[int] = None
) -> List[Dict]:
    """
    Obtém detalhes completos dos canais (estatísticas, uploads recentes).
    """
    api_key = api_key.strip()
    if not api_key or len(api_key) < 10:
        raise ValueError("API key do YouTube não configurada. Configure em Configuração de Dados Híbridos.")
    
    results = []
    
    # Processa em lotes de 50 (limite da API)
    for i in range(0, len(channel_ids), 50):
        batch_ids = channel_ids[i:i+50]
        
        # Busca detalhes dos canais
        channel_params = {
            "part": "snippet,statistics,contentDetails",
            "id": ",".join(batch_ids),
            "key": api_key,
        }

        async with httpx.AsyncClient(timeout=20.0) as client:
            channels_resp = await client.get(CHANNELS_URL, params=channel_params)
        
        if channels_resp.status_code != 200:
            continue
            
        channels_data = channels_resp.json()
        
        for channel in channels_data.get("items", []):
            try:
                stats = channel.get("statistics", {})
                snippet = channel.get("snippet", {})
                content_details = channel.get("contentDetails", {})
                
                subscriber_count = int(stats.get("subscriberCount", 0))
                video_count = int(stats.get("videoCount", 0))
                view_count = int(stats.get("viewCount", 0))
                
                # Filtra por número de inscritos
                if subscriber_count < min_subscribers:
                    continue
                if max_subscribers and subscriber_count > max_subscribers:
                    continue
                
                # Calcula métricas derivadas
                avg_views_per_video = view_count / video_count if video_count > 0 else 0
                engagement_rate = 0  # Precisa buscar vídeos para calcular
                
                channel_data = {
                    "channel_id": channel.get("id"),
                    "title": snippet.get("title", ""),
                    "description": snippet.get("description", ""),
                    "thumbnail_url": _best_thumbnail_url_from_snippet(snippet),
                    "published_at": snippet.get("publishedAt", ""),
                    "country": snippet.get("country", "BR"),
                    "subscriber_count": subscriber_count,
                    "video_count": video_count,
                    "total_views": view_count,
                    "avg_views_per_video": round(avg_views_per_video, 2),
                    "engagement_rate": engagement_rate,
                    "category_id": snippet.get("categoryId", ""),
                    "tags": [],  # Precisa buscar vídeos para extrair tags
                    "uploads_playlist": content_details.get("relatedPlaylists", {}).get("uploads", ""),
                }
                
                results.append(channel_data)
                
            except (ValueError, TypeError) as e:
                print(f"Erro processando canal {channel.get('id')}: {e}")
                continue
    
    # Ordena por número de inscritos (desc)
    results.sort(key=lambda x: x["subscriber_count"], reverse=True)
    
    return results


async def get_trending_channels(
    category_id: Optional[str] = None,
    country: str = "BR",
    max_results: int = 50,
    api_key: str = None
) -> List[Dict]:
    """
    Busca canais em alta (trending) por categoria/país.
    """
    api_key = api_key.strip()
    if not api_key or len(api_key) < 10:
        raise ValueError("API key do YouTube não configurada. Configure em Configuração de Dados Híbridos.")
    
    # Usa search com order="viewCount" para encontrar canais populares
    search_params = {
        "part": "snippet",
        "type": "channel",
        "order": "viewCount",
        "maxResults": min(max_results, 50),
        "regionCode": country,
        "publishedAfter": (datetime.now() - timedelta(days=30)).isoformat() + "Z",
        "key": api_key,
    }
    
    if category_id:
        # Para filtrar por categoria, precisamos buscar vídeos e extrair canais
        video_params = {
            "part": "snippet",
            "type": "video",
            "videoCategoryId": category_id,
            "order": "viewCount",
            "maxResults": min(max_results * 2, 100),  # Mais vídeos para ter variedade
            "regionCode": country,
            "publishedAfter": (datetime.now() - timedelta(days=7)).isoformat() + "Z",
            "key": api_key,
        }
        
        async with httpx.AsyncClient(timeout=20.0) as client:
            videos_resp = await client.get(SEARCH_URL, params=video_params)
        
        if videos_resp.status_code != 200:
            return []
            
        videos_data = videos_resp.json()
        channel_ids = set()
        
        for video in videos_data.get("items", []):
            channel_id = video.get("snippet", {}).get("channelId")
            if channel_id:
                channel_ids.add(channel_id)
        
        return await get_channels_details(list(channel_ids), api_key)
    else:
        # Busca geral de canais populares
        async with httpx.AsyncClient(timeout=20.0) as client:
            search_resp = await client.get(SEARCH_URL, params=search_params)
        
        if search_resp.status_code != 200:
            return []
            
        search_data = search_resp.json()
        channel_ids = []
        
        for item in search_data.get("items", []):
            channel_id = item.get("snippet", {}).get("channelId")
            if channel_id:
                channel_ids.append(channel_id)
        
        return await get_channels_details(channel_ids, api_key)


async def analyze_channel_performance(channel_id: str, api_key: str) -> Dict:
    """
    Análise detalhada do desempenho de um canal específico.
    """
    api_key = api_key.strip()
    if not api_key or len(api_key) < 10:
        raise ValueError("API key do YouTube não configurada. Configure em Configuração de Dados Híbridos.")
    
    # Busca vídeos recentes do canal
    videos_params = {
        "part": "snippet,statistics",
        "channelId": channel_id,
        "order": "date",
        "maxResults": 50,
        "key": api_key,
    }
    
    async with httpx.AsyncClient(timeout=20.0) as client:
        videos_resp = await client.get(VIDEOS_URL, params=videos_params)
    
    if videos_resp.status_code != 200:
        return {}
    
    videos_data = videos_resp.json()
    videos = videos_data.get("items", [])
    
    if not videos:
        return {}
    
    # Análise dos vídeos
    total_views = 0
    total_likes = 0
    total_comments = 0
    vph_values = []
    upload_frequency = {}
    
    for video in videos:
        stats = video.get("statistics", {})
        snippet = video.get("snippet", {})
        
        views = int(stats.get("viewCount", 0))
        likes = int(stats.get("likeCount", 0))
        comments = int(stats.get("commentCount", 0))
        published_at = snippet.get("publishedAt", "")
        
        total_views += views
        total_likes += likes
        total_comments += comments
        
        # Calcula VPH aproximado (views / horas desde publicação)
        try:
            pub_date = datetime.fromisoformat(published_at.replace("Z", "+00:00"))
            hours_old = (datetime.now(pub_date.tzinfo) - pub_date).total_seconds() / 3600
            if hours_old > 0:
                vph = views / hours_old
                vph_values.append(vph)
        except (ValueError, TypeError):
            pass
        
        # Frequência de upload por dia da semana
        try:
            pub_date = datetime.fromisoformat(published_at.replace("Z", "+00:00"))
            day_of_week = pub_date.strftime("%A")
            upload_frequency[day_of_week] = upload_frequency.get(day_of_week, 0) + 1
        except (ValueError, TypeError):
            pass
    
    # Métricas calculadas
    avg_views_per_video = total_views / len(videos) if videos else 0
    avg_likes_per_video = total_likes / len(videos) if videos else 0
    avg_comments_per_video = total_comments / len(videos) if videos else 0
    avg_vph = sum(vph_values) / len(vph_values) if vph_values else 0
    engagement_rate = ((total_likes + total_comments) / total_views * 100) if total_views > 0 else 0
    
    return {
        "channel_id": channel_id,
        "total_videos_analyzed": len(videos),
        "avg_views_per_video": round(avg_views_per_video, 2),
        "avg_likes_per_video": round(avg_likes_per_video, 2),
        "avg_comments_per_video": round(avg_comments_per_video, 2),
        "avg_vph": round(avg_vph, 2),
        "engagement_rate": round(engagement_rate, 2),
        "upload_frequency": upload_frequency,
        "vph_distribution": {
            "min": min(vph_values) if vph_values else 0,
            "max": max(vph_values) if vph_values else 0,
            "median": sorted(vph_values)[len(vph_values)//2] if vph_values else 0,
        }
    }
