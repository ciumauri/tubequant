"""Use case: busca de vídeos no YouTube em tempo real (com cache global de inscritos e discovery)."""

import logging
import time
from typing import Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.user import User
from app.schemas.dashboard import ScrapedVideoItem, SearchVideosLiveResponse
from app.services.magic_score_service import calculate_magic_score, is_outlier
from app.services.youtube_scraper import (
    build_search_sp,
    scrape_youtube_search,
    scrape_youtube_search_continuation,
    scrape_youtube_search_first_page,
)
from app.services.youtube_search_live_data_api import (
    fetch_channels_snippet_batch,
    fetch_channels_statistics_batch,
    fetch_channels_subscriber_counts_batch,
    is_live_search_data_api_continuation,
    pack_live_search_page_token,
    search_videos_live_data_api_page,
    unpack_live_search_page_token,
)
from app.utils.discovery_content_language import resolve_content_language
from app.utils.hybrid_discovery_order import (
    DISCOVERY_SOURCE_NAMES,
    get_ordered_enabled_discovery_sources,
    get_resolved_youtube_data_api_key_for_discovery,
)
from app.utils.view_count_parser import parse_view_count_text
from app.utils.discovery_published_at import parse_video_published_at
from app.core.config import settings

logger = logging.getLogger(__name__)

# Termo genérico para search.list com order=date (varredura sem palavra-chave).
RECENT_GLOBAL_SCAN_QUERY_SEED = "a"

# Máximo de entradas brutas agregadas num único pedido antes de UMA passagem de
# enriquecimento (scraping de inscritos). Chamar o pipeline completo a cada
# página de continuação re-scrapeava todos os vídeos acumulados → latência O(n²).
SEARCH_LIVE_MAX_RAW_AGGREGATE = 500
# recent_scan: primeira página + N continuações (~50 resultados/página na Data API / scrape).
SEARCH_LIVE_RECENT_SCAN_MAX_EXTRA_PAGES = 9
# Entre pedidos de continuação na mesma chamada HTTP (evita 1s × N páginas).
SEARCH_LIVE_CONTINUATION_DELAY_SEC = 0.4
# TTL do cache persistente de inscritos (tabela youtube_channel_subscriber_cache).
SUBSCRIBER_DB_CACHE_MAX_AGE_HOURS = 48


def _thumbnail_url(video_id: str, thumb: str | None) -> str | None:
    if thumb and thumb.strip():
        return thumb.strip()
    return f"https://img.youtube.com/vi/{video_id}/mqdefault.jpg"


def _raw_to_items(
    raw: list[dict],
    query: str,
    country: Optional[str],
    favorited_ids: set[str],
) -> list[ScrapedVideoItem]:
    result = []
    seen_ids: set[str] = set()
    for v in raw:
        video_id = (v.get("video_id") or "").strip()
        if not video_id or video_id in seen_ids:
            continue
        seen_ids.add(video_id)
        view_count_text = v.get("view_count_text")
        vc_direct = v.get("view_count")
        if vc_direct is not None and isinstance(vc_direct, (int, float)):
            view_count = int(vc_direct)
        else:
            view_count = parse_view_count_text(view_count_text)
        channel_sub_count = None
        magic = calculate_magic_score(view_count, channel_sub_count) if view_count else None
        outlier = is_outlier(view_count, channel_sub_count) if (view_count and channel_sub_count) else False
        ratio = (view_count / channel_sub_count) if (view_count and channel_sub_count and channel_sub_count > 0) else None
        pub_text = v.get("published_time_text")
        pub_at = parse_video_published_at(published_time_text=pub_text)
        content_lang = resolve_content_language(
            api_language=v.get("default_language"),
            title=v.get("title"),
            snippet=v.get("youtube_snippet") if isinstance(v.get("youtube_snippet"), dict) else None,
            channel_default_language=v.get("channel_default_language"),
        ) or v.get("content_language")
        result.append(
            ScrapedVideoItem(
                video_id=video_id,
                title=v.get("title"),
                view_count_text=view_count_text,
                channel_title=v.get("channel_title"),
                channel_id=v.get("channel_id"),
                thumbnail_url=_thumbnail_url(video_id, v.get("thumbnail_url")),
                source=query[:64],
                country=None,
                scraped_at=None,
                magic_score=magic,
                is_outlier=outlier,
                is_favorited=video_id in favorited_ids,
                view_count=view_count,
                is_short=(v.get("video_format") or "").strip().lower() == "short"
                or bool(v.get("is_short", False)),
                video_format=(
                    "short"
                    if (v.get("video_format") or "").strip().lower() == "short"
                    or bool(v.get("is_short", False))
                    else "long"
                ),
                duration_seconds=(
                    int(v["duration_seconds"])
                    if v.get("duration_seconds") is not None
                    and int(v["duration_seconds"]) > 0
                    else None
                ),
                published_time_text=pub_text,
                published_at=pub_at,
                outlier_ratio=ratio,
                category_id=(str(v.get("category_id") or "").strip() or None) if v.get("category_id") else None,
                default_language=(str(v.get("default_language") or "").strip() or None)
                if v.get("default_language")
                else None,
                content_language=content_lang,
            )
        )
    return result


class SearchVideosLiveUseCase:
    """Busca vídeos no YouTube em tempo real; persiste cache global (inscritos + índice discovery)."""

    def __init__(self, db: Session):
        self._db = db

    def _get_favorited_ids(self, launch_id: Optional[str], user_id: Optional[str]) -> set[str]:
        if not launch_id or not user_id:
            return set()
        from app.repositories.outlier_favorite_repository import OutlierFavoriteRepository
        fav_repo = OutlierFavoriteRepository(self._db)
        return fav_repo.get_favorited_video_ids(user_id, launch_id)

    def _load_user_for_live(self, user_id: Optional[str]) -> Optional[User]:
        if not user_id:
            return None
        try:
            return self._db.query(User).filter(User.id == UUID(user_id)).first()
        except ValueError:
            return None

    def _resolve_data_api_key_for_live(self, user: Optional[User]) -> Optional[str]:
        """
        Jobs de fundo (warm/seed) não têm ``user_id`` mas precisam da Data API.
        Com user: BYOK + híbridos; sem user: ``YOUTUBE_API_KEY`` do servidor.
        """
        if user is not None:
            kp = get_resolved_youtube_data_api_key_for_discovery(self._db, user)
            return kp[0] if kp else None
        sk = (settings.youtube_api_key or "").strip()
        return sk if sk and len(sk) >= 10 else None

    def _items_full_pipeline(
        self,
        enriched_items: list[ScrapedVideoItem],
        search_type: Optional[str],
        min_views: Optional[int],
        max_views: Optional[int],
        channel_size: Optional[str],
        outliers_only: bool,
        sort_by: Optional[str],
        *,
        subscribers_min: Optional[int] = None,
        subscribers_max: Optional[int] = None,
        multiplier_min: Optional[float] = None,
        multiplier_max: Optional[float] = None,
        exclude_music: bool = False,
    ) -> list[ScrapedVideoItem]:
        """Filtra e ordena para a resposta HTTP (não usar isoladamente para gravar o índice)."""
        items = self._apply_filters(
            enriched_items,
            search_type,
            min_views,
            max_views,
            channel_size,
            subscribers_min=subscribers_min,
            subscribers_max=subscribers_max,
            multiplier_min=multiplier_min,
            multiplier_max=multiplier_max,
            exclude_music=exclude_music,
        )
        if outliers_only:
            items = [v for v in items if (v.outlier_ratio or 0) >= 10]
        if sort_by == "outlier":
            items = sorted(items, key=lambda v: (v.outlier_ratio or 0), reverse=True)
        return items

    def _basic_filtered_raw_count(
        self,
        all_raw: list[dict],
        display_query: str,
        effective_country: Optional[str],
        favorited_ids: set[str],
        search_type: Optional[str],
        min_views: Optional[int],
        max_views: Optional[int],
    ) -> int:
        """Contagem barata (sem scraping de inscritos) para saber quando parar de pedir mais HTML."""
        q = display_query.strip() if display_query else ""
        items = _raw_to_items(all_raw, q, effective_country, favorited_ids)
        filtered = self._apply_filters(
            items, search_type, min_views, max_views, None, basic_only=True
        )
        return len(filtered)

    def _finalize_from_raw(
        self,
        all_raw: list[dict],
        query: str,
        effective_country: Optional[str],
        favorited_ids: set[str],
        next_token: Optional[str],
        search_type: Optional[str],
        min_views: Optional[int],
        max_views: Optional[int],
        channel_size: Optional[str],
        outliers_only: bool,
        sort_by: Optional[str],
        *,
        subscribers_min: Optional[int] = None,
        subscribers_max: Optional[int] = None,
        multiplier_min: Optional[float] = None,
        multiplier_max: Optional[float] = None,
        exclude_music: bool = False,
        result_limit: int = 50,
        data_api_key: Optional[str] = None,
    ) -> SearchVideosLiveResponse:
        q = (query or "").strip()
        from app.services.youtube_video_enrichment import enrich_raw_videos_list

        all_raw = enrich_raw_videos_list(all_raw, data_api_key)
        enriched = _raw_to_items(all_raw, q, effective_country, favorited_ids)
        enriched = self._enrich_with_channel_subs(enriched, data_api_key=data_api_key)
        enriched = self._enrich_with_channel_metadata(enriched, data_api_key=data_api_key)
        # Índice global: persiste tudo que foi enriquecido pela busca, antes dos filtros
        # da UI (outliers_only, multiplicador, excluir música, etc.) — senão o cache mal cresce.
        write_ok, write_err = self._persist_discovery_cache(enriched)
        items = self._items_full_pipeline(
            enriched,
            search_type,
            min_views,
            max_views,
            channel_size,
            outliers_only,
            sort_by,
            subscribers_min=subscribers_min,
            subscribers_max=subscribers_max,
            multiplier_min=multiplier_min,
            multiplier_max=multiplier_max,
            exclude_music=exclude_music,
        )
        return SearchVideosLiveResponse(
            videos=items[:result_limit],
            next_token=next_token,
            discovery_index_candidates=len(enriched),
            discovery_index_write_ok=write_ok,
            discovery_index_write_error=write_err,
        )

    def _persist_discovery_cache(self, items: list[ScrapedVideoItem]) -> tuple[bool, str | None]:
        """Grava/atualiza índice global de discovery. Retorna (ok, mensagem de erro ou None)."""
        if not items:
            return True, None
        try:
            from app.repositories.youtube_video_discovery_cache_repository import (
                YoutubeVideoDiscoveryCacheRepository,
            )

            YoutubeVideoDiscoveryCacheRepository(self._db).upsert_from_live_items(
                items,
                max_rows=SEARCH_LIVE_MAX_RAW_AGGREGATE,
            )
            channel_ids = sorted(
                {(it.channel_id or "").strip() for it in items if (it.channel_id or "").strip()}
            )
            if channel_ids:
                from app.services.discovery_cache_refresh_service import DiscoveryCacheRefreshService
                from app.services.discovery_faceless_classification_service import (
                    classify_faceless_after_discovery_upsert,
                )

                DiscoveryCacheRefreshService(self._db).recompute_baselines_for_channels(channel_ids)
                classify_faceless_after_discovery_upsert(self._db, channel_ids)
            return True, None
        except Exception as exc:
            logger.warning("Discovery cache (youtube_video_discovery_cache) ignorado: %s", exc)
            return False, str(exc)[:240]

    def execute(
        self,
        query: str,
        country: Optional[str] = None,
        limit: int = 50,
        launch_id: Optional[str] = None,
        user_id: Optional[str] = None,
        continuation: Optional[str] = None,
        search_type: Optional[str] = None,
        min_views: Optional[int] = None,
        max_views: Optional[int] = None,
        date_range: Optional[str] = None,
        sort_by: Optional[str] = None,
        channel_size: Optional[str] = None,
        outliers_only: bool = False,
        *,
        recent_scan: bool = False,
        exclude_music: bool = False,
        subscribers_min: Optional[int] = None,
        subscribers_max: Optional[int] = None,
        multiplier_min: Optional[float] = None,
        multiplier_max: Optional[float] = None,
    ) -> SearchVideosLiveResponse:
        """
        Ordem das fontes: Configuração > Dados Híbridos (YouTube Data API, yt-dlp, Playwright).

        ``recent_scan``: termo genérico + ordenação por data (sem palavra-chave).
        """
        # YouTube search.list / scrape: no máx. 50 IDs por página; agregamos várias páginas com recent_scan.
        limit = min(limit, 50)
        favorited_ids = self._get_favorited_ids(launch_id, user_id)
        has_strict_post_filters = bool(
            exclude_music
            or outliers_only
            or (subscribers_min is not None and subscribers_min > 0)
            or (subscribers_max is not None and subscribers_max > 0)
            or (multiplier_min is not None and multiplier_min > 0)
            or (multiplier_max is not None and multiplier_max > 0)
        )
        has_filters = (
            search_type in ("videos", "shorts")
            or (min_views is not None and min_views > 0)
            or (max_views is not None and max_views > 0)
            or has_strict_post_filters
        )
        sp_sort = None if sort_by == "outlier" else sort_by
        sp = build_search_sp(sort_by=sp_sort, date_range=date_range)

        effective_country = country
        if launch_id and user_id:
            from app.repositories.niche_repository import UserLaunchRepository

            launch_repo = UserLaunchRepository(self._db)
            launch = launch_repo.get_by_id(launch_id, user_id)
            if launch and (getattr(launch, "target_market", "") or "BR").upper() == "GLOBAL":
                effective_country = effective_country or "US"

        # Sempre gravar ISO2 no índice / gl — NULL ou inválido quebra contagens por região.
        _ec = (effective_country or "").strip().upper()[:2]
        effective_country = _ec if len(_ec) == 2 and _ec.isalpha() else "BR"

        api_query = RECENT_GLOBAL_SCAN_QUERY_SEED if recent_scan else (query or "").strip()
        display_query = (query or "").strip() if not recent_scan else "recent-scan"

        fin_kw = dict(
            subscribers_min=subscribers_min,
            subscribers_max=subscribers_max,
            multiplier_min=multiplier_min,
            multiplier_max=multiplier_max,
            exclude_music=exclude_music,
        )

        if continuation:
            if is_live_search_data_api_continuation(continuation):
                user = self._load_user_for_live(user_id)
                if not api_query:
                    return SearchVideosLiveResponse(videos=[], next_token=None)
                data_key = self._resolve_data_api_key_for_live(user)
                if not data_key:
                    return SearchVideosLiveResponse(videos=[], next_token=None)
                pt = unpack_live_search_page_token(continuation)
                if not pt:
                    return SearchVideosLiveResponse(videos=[], next_token=None)
                try:
                    raw, next_pt = search_videos_live_data_api_page(
                        data_key,
                        api_query,
                        region_code=effective_country,
                        max_results=limit,
                        page_token=pt,
                        sort_by=sp_sort,
                        date_range=date_range,
                    )
                except RuntimeError as e:
                    logger.warning("search-videos-live Data API continuation: %s", e)
                    return SearchVideosLiveResponse(videos=[], next_token=None)
                all_raw = list(raw)
                packed = pack_live_search_page_token(next_pt)
                return self._finalize_from_raw(
                    all_raw,
                    display_query,
                    effective_country,
                    favorited_ids,
                    packed,
                    search_type,
                    min_views,
                    max_views,
                    channel_size,
                    outliers_only,
                    sort_by,
                    result_limit=limit,
                    data_api_key=data_key,
                    **fin_kw,
                )

            raw, next_token = scrape_youtube_search_continuation(
                continuation, api_key=None, max_videos=limit, country=effective_country
            )
            all_raw = list(raw)
            cont_token = next_token
            extra_pages = 0
            max_extra = (
                SEARCH_LIVE_RECENT_SCAN_MAX_EXTRA_PAGES if recent_scan else 6
            )
            need_oversample = has_strict_post_filters
            while (
                (has_filters or recent_scan)
                and cont_token
                and extra_pages < max_extra
            ):
                if len(all_raw) >= SEARCH_LIVE_MAX_RAW_AGGREGATE:
                    break
                if (
                    not need_oversample
                    and not recent_scan
                    and self._basic_filtered_raw_count(
                        all_raw,
                        display_query,
                        effective_country,
                        favorited_ids,
                        search_type,
                        min_views,
                        max_views,
                    )
                    >= limit
                ):
                    break
                time.sleep(SEARCH_LIVE_CONTINUATION_DELAY_SEC)
                more, cont_token = scrape_youtube_search_continuation(
                    cont_token, api_key=None, max_videos=limit, country=effective_country
                )
                if not more:
                    break
                seen = {v.get("video_id") for v in all_raw}
                for v in more:
                    vid = (v.get("video_id") or "").strip()
                    if vid and vid not in seen:
                        seen.add(vid)
                        all_raw.append(v)
                next_token = cont_token
                extra_pages += 1

            enrich_key: Optional[str] = None
            if user_id:
                u_sc = self._load_user_for_live(user_id)
                if u_sc:
                    k_sc = get_resolved_youtube_data_api_key_for_discovery(self._db, u_sc)
                    if k_sc:
                        enrich_key = k_sc[0]
            return self._finalize_from_raw(
                all_raw,
                display_query,
                effective_country,
                favorited_ids,
                next_token,
                search_type,
                min_views,
                max_views,
                channel_size,
                outliers_only,
                sort_by,
                result_limit=limit,
                data_api_key=enrich_key,
                **fin_kw,
            )

        if not api_query:
            return SearchVideosLiveResponse(videos=[], next_token=None)

        user = self._load_user_for_live(user_id)
        sources = (
            get_ordered_enabled_discovery_sources(self._db, user)
            if user
            else list(DISCOVERY_SOURCE_NAMES)
        )
        if not sources:
            return SearchVideosLiveResponse(videos=[], next_token=None)

        qstrip = api_query

        for src in sources:
            if src == "youtube_api":
                api_key = self._resolve_data_api_key_for_live(user)
                if not api_key:
                    continue
                try:
                    all_raw = []
                    next_pt: Optional[str] = None
                    page_token: Optional[str] = None
                    need_oversample = has_strict_post_filters
                    max_pages = 10 if recent_scan else 7
                    for _ in range(max_pages):
                        raw, next_pt = search_videos_live_data_api_page(
                            api_key,
                            qstrip,
                            region_code=effective_country,
                            max_results=limit,
                            page_token=page_token,
                            sort_by=sp_sort,
                            date_range=date_range,
                        )
                        all_raw.extend(raw)
                        if not next_pt:
                            break
                        if not recent_scan and not has_filters:
                            break
                        if len(all_raw) >= SEARCH_LIVE_MAX_RAW_AGGREGATE:
                            break
                        if (
                            not need_oversample
                            and not recent_scan
                            and self._basic_filtered_raw_count(
                                all_raw,
                                display_query,
                                effective_country,
                                favorited_ids,
                                search_type,
                                min_views,
                                max_views,
                            )
                            >= limit
                        ):
                            break
                        page_token = next_pt
                        time.sleep(0.05)
                    if not all_raw:
                        continue
                    packed = pack_live_search_page_token(next_pt)
                    return self._finalize_from_raw(
                        all_raw,
                        display_query,
                        effective_country,
                        favorited_ids,
                        packed,
                        search_type,
                        min_views,
                        max_views,
                        channel_size,
                        outliers_only,
                        sort_by,
                        result_limit=limit,
                        data_api_key=api_key,
                        **fin_kw,
                    )
                except RuntimeError as e:
                    logger.warning("search-videos-live Data API: %s", e)
                    continue
            elif src in ("ytdlp", "playwright"):
                raw, next_token, _ = scrape_youtube_search_first_page(
                    qstrip, max_videos=limit, country=effective_country, sp=sp
                )
                all_raw = list(raw)
                cont_token = next_token
                extra_pages = 0
                max_extra = (
                    SEARCH_LIVE_RECENT_SCAN_MAX_EXTRA_PAGES if recent_scan else 6
                )
                need_oversample = has_strict_post_filters
                while (
                    (has_filters or recent_scan)
                    and cont_token
                    and extra_pages < max_extra
                ):
                    if len(all_raw) >= SEARCH_LIVE_MAX_RAW_AGGREGATE:
                        break
                    if (
                        not need_oversample
                        and not recent_scan
                        and self._basic_filtered_raw_count(
                            all_raw,
                            display_query,
                            effective_country,
                            favorited_ids,
                            search_type,
                            min_views,
                            max_views,
                        )
                        >= limit
                    ):
                        break
                    time.sleep(SEARCH_LIVE_CONTINUATION_DELAY_SEC)
                    more, cont_token = scrape_youtube_search_continuation(
                        cont_token, api_key=None, max_videos=limit, country=effective_country
                    )
                    if not more:
                        break
                    seen = {v.get("video_id") for v in all_raw}
                    for v in more:
                        vid = (v.get("video_id") or "").strip()
                        if vid and vid not in seen:
                            seen.add(vid)
                            all_raw.append(v)
                    next_token = cont_token
                    extra_pages += 1

                if not all_raw:
                    continue
                scrape_enrich_key: Optional[str] = None
                if user:
                    k_sc = get_resolved_youtube_data_api_key_for_discovery(self._db, user)
                    if k_sc:
                        scrape_enrich_key = k_sc[0]
                return self._finalize_from_raw(
                    all_raw,
                    display_query,
                    effective_country,
                    favorited_ids,
                    next_token,
                    search_type,
                    min_views,
                    max_views,
                    channel_size,
                    outliers_only,
                    sort_by,
                    result_limit=limit,
                    data_api_key=scrape_enrich_key,
                    **fin_kw,
                )

        return SearchVideosLiveResponse(videos=[], next_token=None)

    def _enrich_with_channel_subs(
        self,
        items: list[ScrapedVideoItem],
        *,
        data_api_key: Optional[str] = None,
    ) -> list[ScrapedVideoItem]:
        """
        Preenche channel_sub_count: 1) scrape watch page (dono do vídeo);
        2) Data API plataforma se ainda faltar; 3) cache BD só como último recurso.
        Não começa pelo cache BD (evita reutilizar 109K do sidebar).
        """
        from app.repositories.youtube_channel_subscriber_cache_repository import (
            YoutubeChannelSubscriberCacheRepository,
        )
        from app.services.youtube_scraper import scrape_channel_subscriber_counts

        channel_video_map: dict[str, str | None] = {}
        for it in items:
            if it.channel_id and it.channel_id not in channel_video_map:
                channel_video_map[it.channel_id] = it.video_id

        if not channel_video_map:
            return items

        all_ids = list(channel_video_map.keys())
        sub_counts: dict[str, Optional[int]] = {cid: None for cid in all_ids}

        to_scrape = {
            cid: channel_video_map[cid]
            for cid in all_ids
            if channel_video_map.get(cid)
        }
        if to_scrape:
            scraped = scrape_channel_subscriber_counts(
                to_scrape,
                max_workers=min(8, max(1, len(to_scrape))),
                bypass_memory_cache=True,
            )
            for cid, n in scraped.items():
                if n is not None:
                    sub_counts[cid] = n

        from app.utils.subscriber_count_validation import (
            coalesce_subscriber_count,
            is_subscriber_count_suspicious_for_views,
        )

        max_views_by_channel: dict[str, int] = {}
        for it in items:
            if not it.channel_id or it.view_count is None:
                continue
            prev = max_views_by_channel.get(it.channel_id, 0)
            max_views_by_channel[it.channel_id] = max(prev, int(it.view_count))

        scraped_counts = dict(sub_counts)
        for cid in all_ids:
            views = max_views_by_channel.get(cid)
            if is_subscriber_count_suspicious_for_views(sub_counts.get(cid), views):
                sub_counts[cid] = None

        missing = [c for c in all_ids if sub_counts.get(c) is None]
        if missing and data_api_key:
            api_counts = fetch_channels_subscriber_counts_batch(data_api_key, missing)
            for cid in missing:
                merged = coalesce_subscriber_count(
                    scraped=scraped_counts.get(cid),
                    api=api_counts.get(cid),
                    view_count=max_views_by_channel.get(cid),
                )
                if merged is not None:
                    sub_counts[cid] = merged

        missing = [c for c in all_ids if sub_counts.get(c) is None]
        if missing:
            try:
                db_map = YoutubeChannelSubscriberCacheRepository(self._db).get_fresh_map(
                    missing,
                    max_age_hours=SUBSCRIBER_DB_CACHE_MAX_AGE_HOURS,
                )
                for cid, n in db_map.items():
                    if n is None:
                        continue
                    views = max_views_by_channel.get(cid)
                    if is_subscriber_count_suspicious_for_views(n, views):
                        continue
                    sub_counts[cid] = n
            except Exception as exc:
                logger.warning("Cache DB de inscritos ignorado: %s", exc)

        stats_to_persist: dict[str, dict[str, int | None]] = {}
        if all_ids and data_api_key:
            try:
                fresh_stats = fetch_channels_statistics_batch(data_api_key, all_ids)
                for cid, row in fresh_stats.items():
                    merged = coalesce_subscriber_count(
                        scraped=scraped_counts.get(cid),
                        api=row.get("subscriber_count"),
                        view_count=max_views_by_channel.get(cid),
                    )
                    stats_to_persist[cid] = {
                        "subscriber_count": merged if merged is not None else row.get("subscriber_count"),
                        "channel_total_views": row.get("channel_total_views"),
                        "channel_video_count": row.get("channel_video_count"),
                    }
                    if merged is not None:
                        sub_counts[cid] = merged
            except Exception as exc:
                logger.warning("channels.list statistics ignorado: %s", exc)
        if stats_to_persist:
            try:
                YoutubeChannelSubscriberCacheRepository(self._db).upsert_statistics(stats_to_persist)
            except Exception as exc:
                logger.warning("Falha ao persistir estatísticas de canal: %s", exc)
        else:
            to_persist = {cid: sub_counts.get(cid) for cid in all_ids if sub_counts.get(cid) is not None}
            if to_persist:
                try:
                    YoutubeChannelSubscriberCacheRepository(self._db).upsert_counts(to_persist)
                except Exception as exc:
                    logger.warning("Falha ao persistir cache de inscritos: %s", exc)

        out = []
        for it in items:
            ch_subs = sub_counts.get(it.channel_id) if it.channel_id else None
            if ch_subs is None:
                out.append(it)
                continue
            magic = calculate_magic_score(it.view_count, ch_subs) if it.view_count else None
            outlier = is_outlier(it.view_count, ch_subs) if (it.view_count and ch_subs) else False
            ratio = (it.view_count / ch_subs) if (it.view_count and ch_subs and ch_subs > 0) else None
            out.append(
                it.model_copy(
                    update={
                        "magic_score": magic,
                        "is_outlier": outlier,
                        "channel_sub_count": ch_subs,
                        "outlier_ratio": ratio,
                    }
                )
            )
        return out

    def _enrich_with_channel_metadata(
        self,
        items: list[ScrapedVideoItem],
        *,
        data_api_key: Optional[str] = None,
    ) -> list[ScrapedVideoItem]:
        """País + idioma padrão do canal (channels.list snippet); re-resolve idioma do vídeo."""
        from app.services.youtube_scraper import scrape_channel_countries_batch

        channel_ids = list({it.channel_id for it in items if it.channel_id})
        if not channel_ids:
            return items

        meta_map: dict[str, dict[str, str | None]] = {}
        if data_api_key:
            try:
                meta_map = fetch_channels_snippet_batch(data_api_key, channel_ids)
            except Exception as exc:
                logger.warning("channels.snippet batch ignorado: %s", exc)

        missing = [cid for cid in channel_ids if not meta_map.get(cid, {}).get("country")]
        if missing:
            try:
                scraped = scrape_channel_countries_batch(missing, max_workers=6)
                for cid, cc in scraped.items():
                    if cc and cid not in meta_map:
                        meta_map[cid] = {"country": cc, "default_language": None}
                    elif cc:
                        meta_map[cid]["country"] = cc
            except Exception as exc:
                logger.warning("scrape channel country ignorado: %s", exc)

        out: list[ScrapedVideoItem] = []
        for it in items:
            row = meta_map.get(it.channel_id or "", {}) if it.channel_id else {}
            ch_lang = (row.get("default_language") or "").strip() or None
            cc = row.get("country")
            lang = resolve_content_language(
                api_language=it.default_language,
                title=it.title,
                channel_default_language=ch_lang,
            ) or it.content_language
            out.append(
                it.model_copy(
                    update={
                        "country": cc,
                        "channel_default_language": ch_lang,
                        "content_language": lang,
                    }
                )
            )
        return out

    def _apply_filters(
        self,
        items: list[ScrapedVideoItem],
        search_type: Optional[str],
        min_views: Optional[int],
        max_views: Optional[int],
        channel_size: Optional[str] = None,
        *,
        subscribers_min: Optional[int] = None,
        subscribers_max: Optional[int] = None,
        multiplier_min: Optional[float] = None,
        multiplier_max: Optional[float] = None,
        exclude_music: bool = False,
        basic_only: bool = False,
    ) -> list[ScrapedVideoItem]:
        out = items
        if search_type == "videos":
            out = [
                v
                for v in out
                if (getattr(v, "video_format", None) or ("short" if v.is_short else "long")) == "long"
            ]
        elif search_type == "shorts":
            out = [
                v
                for v in out
                if (getattr(v, "video_format", None) or ("short" if v.is_short else "long")) == "short"
            ]
        if min_views is not None and min_views > 0:
            out = [v for v in out if (v.view_count or 0) >= min_views]
        if max_views is not None and max_views > 0:
            out = [v for v in out if (v.view_count or 0) <= max_views]
        if basic_only:
            return out
        if channel_size:
            _channel_size_bounds = {
                '0-10k':    (0, 10_000),
                '10k-100k': (10_000, 100_000),
                '100k-1m':  (100_000, 1_000_000),
                '1m+':      (1_000_000, None),
            }
            bounds = _channel_size_bounds.get(channel_size)
            if bounds:
                lo, hi = bounds
                filtered = [v for v in out if v.channel_sub_count is not None and (v.channel_sub_count or 0) >= lo and (hi is None or (v.channel_sub_count or 0) < hi)]
                if filtered:
                    out = filtered
        if subscribers_min is not None and subscribers_min > 0:
            out = [v for v in out if (v.channel_sub_count or 0) >= subscribers_min]
        if subscribers_max is not None and subscribers_max > 0:
            out = [v for v in out if v.channel_sub_count is not None and (v.channel_sub_count or 0) <= subscribers_max]
        if multiplier_min is not None and multiplier_min > 0:
            out = [v for v in out if (v.outlier_ratio or 0) >= multiplier_min]
        if multiplier_max is not None and multiplier_max > 0:
            out = [v for v in out if (v.outlier_ratio or 0) <= multiplier_max]
        if exclude_music:
            out = [
                v
                for v in out
                if (v.category_id or "") != "10"
                and not str(v.channel_title or "").lower().rstrip().endswith(" - topic")
            ]
        return out

    def execute_all(
        self,
        query: str,
        country: Optional[str] = None,
        limit: int = 150,
        launch_id: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> list[ScrapedVideoItem]:
        """Busca todos os vídeos de uma vez (comportamento anterior, sem paginação)."""
        raw = scrape_youtube_search(
            query=query.strip(),
            max_videos=min(limit, 150),
            country=country,
        )
        favorited_ids = self._get_favorited_ids(launch_id, user_id)
        return _raw_to_items(raw, query.strip(), country, favorited_ids)
