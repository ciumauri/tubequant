"""
Motor D: Channel Intelligence — Modelagem profunda de canal.
Recebe URL ou ID do canal e devolve Raio-X: top vídeos, pilares de conteúdo, tendência e ideias de títulos via IA.
"""
import asyncio
import logging
import re
from collections import Counter
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

import httpx

from app.services.youtube_resolve import is_channel_id, resolve_handle_to_channel_id

logger = logging.getLogger(__name__)

SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"
VIDEOS_URL = "https://www.googleapis.com/youtube/v3/videos"
CHANNELS_URL = "https://www.googleapis.com/youtube/v3/channels"

_YOUTUBE_ASYNC_ATTEMPTS = 4
_YOUTUBE_ASYNC_BACKOFF_START = 1.2


def parse_youtube_content_duration(iso: str | None) -> int | None:
    """
    Converte YouTube data API contentDetails.duration (ISO 8601) para segundos.
    Ex.: PT8M15S, PT1H, P0DT0S, P1DT2H, P1W, P1D, PT45S
    """
    s = (iso or "").strip()
    if not s or not s.startswith("P"):
        return None
    t_idx = s.find("T")
    dpart = s[:t_idx] if t_idx != -1 else s
    tpart = s[t_idx + 1 :] if t_idx != -1 else ""
    days = 0
    mw = re.search(r"(\d+)W", dpart)
    if mw:
        days += int(mw.group(1)) * 7
    md = re.search(r"(\d+)D", dpart)
    if md:
        days += int(md.group(1))
    h = 0
    mnt = 0
    secf = 0.0
    if tpart:
        a = re.search(r"(\d+)H", tpart)
        b = re.search(r"(\d+)M", tpart)
        c = re.search(r"(\d+(?:\.\d+)?)S", tpart)
        if a:
            h = int(a.group(1))
        if b:
            mnt = int(b.group(1))
        if c:
            secf = float(c.group(1))
    return int(days * 86400 + h * 3600 + mnt * 60 + secf)


async def _http_get_async_with_retries(
    client: httpx.AsyncClient,
    url: str,
    *,
    params: dict,
) -> httpx.Response:
    """GET assíncrono com retries (rede Docker / YouTube intermitente)."""
    delay = _YOUTUBE_ASYNC_BACKOFF_START
    last_exc: BaseException | None = None
    for attempt in range(_YOUTUBE_ASYNC_ATTEMPTS):
        try:
            return await client.get(url, params=params)
        except (httpx.ConnectError, httpx.ReadTimeout, httpx.WriteTimeout, httpx.ConnectTimeout) as e:
            last_exc = e
            logger.warning(
                "channel_model_service: GET %s falhou (%s), tentativa %s/%s",
                url,
                type(e).__name__,
                attempt + 1,
                _YOUTUBE_ASYNC_ATTEMPTS,
            )
            if attempt < _YOUTUBE_ASYNC_ATTEMPTS - 1:
                await asyncio.sleep(delay)
                delay = min(delay * 1.65, 10.0)
    raise RuntimeError(
        "Não foi possível ligar à YouTube Data API (rede temporariamente indisponível). "
        "Tente novamente em alguns segundos."
    ) from last_exc


def resolve_channel_input(channel_url_or_id: str, api_key: str) -> str:
    """
    Resolve URL ou handle para channel_id (UC...).
    Aceita: UC..., youtube.com/channel/UC..., youtube.com/@handle, @handle.
    """
    raw = (channel_url_or_id or "").strip()
    if not raw:
        raise ValueError("URL ou ID do canal é obrigatório")

    # Já é ID
    if is_channel_id(raw):
        return raw

    # URL: youtube.com/channel/UC...
    m = re.search(r"youtube\.com/channel/(UC[\w-]{22})", raw, re.I)
    if m:
        return m.group(1)

    # URL: youtube.com/@handle ou /c/...
    m = re.search(r"youtube\.com/(?:@|c/)([\w.-]+)", raw, re.I)
    if m:
        handle = m.group(1)
        return resolve_handle_to_channel_id(f"@{handle}", api_key)

    # Só @handle ou handle
    if re.match(r"^@?[\w.-]+$", raw):
        return resolve_handle_to_channel_id(raw if raw.startswith("@") else f"@{raw}", api_key)

    raise ValueError("Formato de URL ou ID do canal não reconhecido. Use: link do canal ou ID (UC...)")


async def get_channel_top_videos(
    channel_id: str,
    api_key: str,
    max_results: int = 30,
    published_after_days: int = 180,
) -> List[Dict[str, Any]]:
    """
    Busca os vídeos mais vistos do canal (últimos N dias).
    Usa search.list (order=viewCount) + videos.list para detalhes.
    """
    api_key = (api_key or "").strip()
    if not api_key or len(api_key) < 10:
        raise ValueError("API key do YouTube não configurada.")

    published_after = (datetime.utcnow() - timedelta(days=published_after_days)).strftime("%Y-%m-%dT00:00:00Z")

    # 1) search.list: vídeos do canal ordenados por viewCount
    search_params = {
        "part": "id",
        "channelId": channel_id,
        "type": "video",
        "order": "viewCount",
        "maxResults": min(max_results, 50),
        "publishedAfter": published_after,
        "key": api_key,
    }

    async with httpx.AsyncClient(timeout=25.0) as client:
        search_resp = await _http_get_async_with_retries(client, SEARCH_URL, params=search_params)

    if search_resp.status_code != 200:
        err = search_resp.json().get("error", {}) if search_resp.headers.get("content-type", "").startswith("application/json") else {}
        raise RuntimeError(err.get("message", search_resp.text) or "Falha ao buscar vídeos do canal")

    search_data = search_resp.json()
    items = search_data.get("items") or []
    video_ids = []
    for it in items:
        vid = (it.get("id") or {}).get("videoId")
        if vid:
            video_ids.append(vid)

    if not video_ids:
        return []

    # 2) videos.list: snippet + statistics + topicDetails (lotes de 50)
    results = []
    for i in range(0, len(video_ids), 50):
        batch = video_ids[i : i + 50]
        vid_params = {
            "part": "snippet,statistics,topicDetails,contentDetails",
            "id": ",".join(batch),
            "key": api_key,
        }
        async with httpx.AsyncClient(timeout=25.0) as client:
            vid_resp = await _http_get_async_with_retries(client, VIDEOS_URL, params=vid_params)
        if vid_resp.status_code != 200:
            continue
        vid_data = vid_resp.json()
        for v in vid_data.get("items") or []:
            sid = v.get("id")
            if not sid:
                continue
            snippet = v.get("snippet") or {}
            stats = v.get("statistics") or {}
            topic = v.get("topicDetails") or {}
            cdetails = v.get("contentDetails") or {}
            thumbnails = snippet.get("thumbnails") or {}
            thumb = thumbnails.get("medium") or thumbnails.get("default") or thumbnails.get("high") or {}
            try:
                view_count = int(stats.get("viewCount") or 0)
            except (TypeError, ValueError):
                view_count = 0
            raw_dur = (cdetails.get("duration") or "").strip()
            dur_sec = parse_youtube_content_duration(raw_dur) if raw_dur else None
            results.append({
                "id": sid,
                "title": (snippet.get("title") or "").strip() or "",
                "description": (snippet.get("description") or "").strip() or "",
                "category_id": (snippet.get("categoryId") or "").strip() or "",
                "tags": list(snippet.get("tags") or []),
                "topic_categories": list(topic.get("topicCategories") or []),
                "published_at": (snippet.get("publishedAt") or "").strip(),
                "thumbnail_url": (thumb.get("url") or "").strip(),
                "view_count": view_count,
                "duration_seconds": dur_sec,
            })

    return results


def aggregate_topics(videos: List[Dict[str, Any]], top_n: int = 3) -> List[Dict[str, Any]]:
    """
    Agrupa vídeos por tema usando palavras mais frequentes nos títulos.
    Retorna top_n pilares com: topic_label, pct_views, avg_views, video_count, sample_titles.
    """
    if not videos:
        return []

    # Palavras comuns a ignorar (pt + en)
    stop = {
        "o", "a", "os", "as", "um", "uma", "de", "da", "do", "das", "dos", "em", "no", "na", "e", "ou", "que",
        "para", "com", "por", "se", "como", "mais", "mas", "ao", "ele", "ela", "dos", "das", "the", "a", "an",
        "of", "to", "in", "for", "on", "with", "how", "why", "what", "you", "your", "this", "that", "is", "are",
    }

    # Contagem de palavras por vídeo e views por “tema” (palavra-chave)
    word_total_views: Counter = Counter()
    word_count: Counter = Counter()

    for v in videos:
        title = (v.get("title") or "").lower()
        views = v.get("view_count") or 0
        words = re.findall(r"\b[\wáéíóúàèìòùâêîôûãõç]+\b", title)
        for w in words:
            if len(w) < 3 or w in stop:
                continue
            word_total_views[w] += views
            word_count[w] += 1

    total_views = sum(v.get("view_count") or 0 for v in videos)
    if total_views == 0:
        return []

    # Top palavras por views agregadas
    by_views = word_total_views.most_common(top_n * 3)
    seen_words: set = set()
    pillars = []

    for word, sum_views in by_views:
        if word in seen_words:
            continue
        seen_words.add(word)
        pct = round(100 * sum_views / total_views, 1)
        count = word_count[word]
        avg = round(sum_views / count, 0) if count else 0
        sample = [v["title"] for v in videos if word in (v.get("title") or "").lower()][:3]
        pillars.append({
            "topic_label": word.capitalize(),
            "pct_views": pct,
            "avg_views": int(avg),
            "video_count": count,
            "sample_titles": sample,
        })
        if len(pillars) >= top_n:
            break

    return pillars


# IDs YouTube (video.snippet.categoryId) → termos em inglês para alinhar ao catálogo (subnichos seed em EN).
_YT_VIDEO_CATEGORY_KEYWORDS: dict[str, str] = {
    "1": "film animation movies",
    "2": "automotive cars vehicles",
    "10": "music",
    "15": "pets animals",
    "17": "sports soccer football athletic game highlights competition",
    "19": "travel tourism",
    "20": "gaming video games",
    "22": "vlogs lifestyle people blogs",
    "23": "comedy humor",
    "24": "entertainment",
    "25": "news politics",
    "26": "how to tutorials diy style fashion",
    "27": "education learning",
    "28": "science technology",
    "29": "nonprofit activism charity",
}


def youtube_video_category_primary_hints(
    videos: List[Dict[str, Any]],
    *,
    min_fraction: float = 0.28,
) -> List[str]:
    """
    Quando uma categoria de vídeo domina a amostra, retorna hints textuais (inglês) para o match
    de nicho — útil quando títulos estão em português e os subnichos do catálogo estão em inglês.
    """
    if not videos:
        return []
    counts: Counter = Counter()
    for v in videos:
        cid = str((v.get("category_id") or "")).strip()
        if cid:
            counts[cid] += 1
    if not counts:
        return []
    top_id, top_n = counts.most_common(1)[0]
    if top_n / len(videos) < min_fraction:
        return []
    hint = _YT_VIDEO_CATEGORY_KEYWORDS.get(top_id)
    if not hint:
        return []
    return [hint]


def compute_trend(videos: List[Dict[str, Any]], last_n: int = 5) -> str:
    """
    Compara média de views dos últimos N vídeos com o restante.
    Retorna "up", "down" ou "stable".
    """
    if len(videos) < last_n + 2:
        return "stable"
    # Ordenar por data (mais recente primeiro) — assumindo que a ordem da API já é viewCount, vamos por índice: últimos N = mais recentes se tivéssemos por data; aqui não temos data ordenada. Simplificar: últimos N da lista (que é por viewCount) não fazem sentido para "tendência". Melhor: ordenar por published_at e então últimos 5 vs resto.
    by_date = sorted(videos, key=lambda x: x.get("published_at") or "", reverse=True)
    last = by_date[:last_n]
    rest = by_date[last_n:]
    avg_last = sum(v.get("view_count") or 0 for v in last) / len(last) if last else 0
    avg_rest = sum(v.get("view_count") or 0 for v in rest) / len(rest) if rest else 0
    if avg_rest == 0:
        return "stable"
    ratio = avg_last / avg_rest
    if ratio >= 1.2:
        return "up"
    if ratio <= 0.8:
        return "down"
    return "stable"


async def get_channel_info(channel_id: str, api_key: str) -> Dict[str, Any]:
    """Retorna título, thumbnail e estatísticas do canal (inscritos, vídeos, visualizações totais)."""
    params = {
        "part": "snippet,statistics,topicDetails",
        "id": channel_id,
        "key": api_key.strip(),
    }
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await _http_get_async_with_retries(client, CHANNELS_URL, params=params)
    if resp.status_code != 200:
        return {
            "title": "",
            "thumbnail_url": "",
            "description": "",
            "topic_categories": [],
            "subscriber_count": 0,
            "video_count": 0,
            "view_count": 0,
        }
    data = resp.json()
    items = data.get("items") or []
    if not items:
        return {
            "title": "",
            "thumbnail_url": "",
            "description": "",
            "topic_categories": [],
            "subscriber_count": 0,
            "video_count": 0,
            "view_count": 0,
        }
    s = items[0].get("snippet") or {}
    stats = items[0].get("statistics") or {}
    topic = items[0].get("topicDetails") or {}
    thumb = (s.get("thumbnails") or {}).get("medium") or {}
    try:
        subscriber_count = int(stats.get("subscriberCount") or 0)
    except (TypeError, ValueError):
        subscriber_count = 0
    try:
        video_count = int(stats.get("videoCount") or 0)
    except (TypeError, ValueError):
        video_count = 0
    try:
        view_count = int(stats.get("viewCount") or 0)
    except (TypeError, ValueError):
        view_count = 0
    return {
        "title": (s.get("title") or "").strip(),
        "thumbnail_url": (thumb.get("url") or "").strip(),
        "description": (s.get("description") or "").strip(),
        "topic_categories": list(topic.get("topicCategories") or []),
        "subscriber_count": subscriber_count,
        "video_count": video_count,
        "view_count": view_count,
    }


def build_channel_titles_prompt(top_titles: List[str], channel_name: str, max_titles: int = 10) -> str:
    """Monta o prompt para a IA sugerir 5 novos títulos no estilo do canal."""
    titles_text = "\n".join(f"- {t}" for t in (top_titles or [])[:max_titles])
    return (
        f"Analise os títulos de sucesso do canal \"{channel_name}\" abaixo e sugira 5 NOVOS títulos de vídeos "
        "que esse canal ainda não gravou, mas que teriam alta taxa de clique no YouTube. "
        "Mantenha o tom, estilo e formato. Responda APENAS com uma lista numerada (1. a 5.), um título por linha, sem explicação.\n\n"
        "Títulos de sucesso do canal:\n"
        f"{titles_text}"
    )


def parse_suggested_titles(llm_content: str) -> List[str]:
    """Extrai até 5 títulos da resposta da IA (lista numerada)."""
    if not llm_content or not isinstance(llm_content, str):
        return []
    lines = [ln.strip() for ln in llm_content.strip().splitlines() if ln.strip()]
    titles = []
    for ln in lines:
        # Remove prefixo "1.", "2.", "1)", "-", etc.
        cleaned = re.sub(r"^\s*\d+[.)]\s*", "", ln).strip()
        cleaned = re.sub(r"^-\s*", "", cleaned).strip()
        if cleaned and len(titles) < 5:
            titles.append(cleaned)
    return titles[:5]


def build_strategy_titles_prompt(pillar_labels: List[str], channel_title: str = "") -> str:
    """Monta o prompt para a IA sugerir 3 títulos que misturam os pilares (top assuntos)."""
    topics = ", ".join(pillar_labels[:5]) if pillar_labels else "os temas do canal"
    ctx = f" do canal \"{channel_title}\"" if channel_title else ""
    return (
        f"Com base nos principais assuntos de um canal no YouTube{ctx} — {topics} — "
        "sugira exatamente 3 títulos de vídeos que MISTUREM dois ou mais desses assuntos em uma única ideia. "
        "Exemplo: se os assuntos são 'Opentelemetry' e 'Prática', uma sugestão pode ser "
        "'Como usar Opentelemetry na prática: tutorial completo'. "
        "Responda APENAS com uma lista numerada (1. 2. 3.), um título por linha, sem explicação."
    )


def parse_suggested_strategy_titles(llm_content: str) -> List[str]:
    """Extrai até 3 títulos da resposta da IA (lista numerada). Tolera markdown e vários formatos."""
    if not llm_content or not isinstance(llm_content, str):
        return []
    text = llm_content.strip()
    # Remove blocos de código markdown (``` ... ```)
    text = re.sub(r"^```\w*\s*\n?", "", text)
    text = re.sub(r"\n?```\s*$", "", text)
    text = text.strip()
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    titles: List[str] = []
    for ln in lines:
        # Remove prefixos comuns: "1.", "2)", "1)", "- ", "* ", etc.
        cleaned = re.sub(r"^\s*\d+[.)]\s*", "", ln).strip()
        cleaned = re.sub(r"^[-\*]\s+", "", cleaned).strip()
        cleaned = re.sub(r"^[\d.]+\s+", "", cleaned).strip()
        if cleaned and len(cleaned) > 3 and len(titles) < 3:
            # Ignora linhas que parecem explicação (muito curtas ou só pontuação)
            if not re.match(r"^[\s\W]+$", cleaned):
                titles.append(cleaned)
    if len(titles) >= 3:
        return titles[:3]
    # Fallback: pega as primeiras 3 linhas não vazias como títulos
    fallback = []
    for ln in lines:
        s = re.sub(r"^\s*\d+[.)]\s*", "", ln).strip()
        s = re.sub(r"^[-\*]\s+", "", s).strip()
        if s and len(s) > 2 and len(fallback) < 3:
            fallback.append(s)
    return (titles or fallback)[:3]


COMMENT_THREADS_URL = "https://www.googleapis.com/youtube/v3/commentThreads"


def fetch_top_video_comments(
    video_id: str,
    api_key: str,
    *,
    max_results: int = 25,
) -> list[dict[str, str]]:
    """
    Amostra de comentários de topo (relevância) para intenção do público.
    Retorna lista de {text, author} (text truncado na API já vem limpo).
    """
    vid = (video_id or "").strip()
    key = (api_key or "").strip()
    if not vid or not key or len(key) < 10:
        return []

    params = {
        "part": "snippet",
        "videoId": vid,
        "maxResults": min(max(max_results, 1), 100),
        "order": "relevance",
        "textFormat": "plainText",
        "key": key,
    }
    try:
        with httpx.Client(timeout=15.0) as client:
            resp = client.get(COMMENT_THREADS_URL, params=params)
    except httpx.RequestError:
        return []

    if resp.status_code != 200:
        return []

    out: list[dict[str, str]] = []
    data = resp.json()
    for it in data.get("items") or []:
        sn = (it.get("snippet") or {}).get("topLevelComment") or {}
        sn = (sn.get("snippet") or {}) if isinstance(sn, dict) else {}
        text = (sn.get("textDisplay") or sn.get("textOriginal") or "").strip()
        author = (sn.get("authorDisplayName") or "").strip()
        if text:
            out.append({"text": text[:2000], "author": author})
    return out
