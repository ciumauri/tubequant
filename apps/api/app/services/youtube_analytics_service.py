"""
YouTube Analytics API v2 — relatórios de views, inscritos ganhos, etc.
Requer OAuth do usuário com escopos yt-analytics.readonly e youtube.readonly.
"""
from datetime import datetime, timedelta, timezone

import httpx
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.user import User
from app.services.google_oauth_service import get_oauth_service

REPORTS_URL = "https://youtubeanalytics.googleapis.com/v2/reports"
CHANNELS_MINE_URL = "https://www.googleapis.com/youtube/v3/channels"

# Token considerado expirado 5 min antes
TOKEN_EXPIRY_BUFFER = timedelta(minutes=5)


def get_valid_google_token(user: User, db: Session) -> str:
    """Retorna um access_token válido; renova e atualiza o user no DB se expirado."""
    if not user.google_refresh_token:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Conecte sua conta Google (login com Google) para acessar analytics do seu canal.",
        )
    now = datetime.now(timezone.utc)
    expires_at = user.google_token_expires_at
    if expires_at and (now + TOKEN_EXPIRY_BUFFER) < expires_at and user.google_access_token:
        return user.google_access_token
    oauth = get_oauth_service()
    tokens = oauth.refresh_access_token(user.google_refresh_token)
    access_token = tokens.get("access_token")
    if not access_token:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Não foi possível renovar o token Google",
        )
    expires_in = tokens.get("expires_in", 3600)
    user.google_access_token = access_token
    user.google_token_expires_at = now + timedelta(seconds=expires_in)
    db.commit()
    db.refresh(user)
    return access_token


def get_my_youtube_channel_id(access_token: str) -> str | None:
    """Retorna o channel ID do canal do usuário autenticado (mine=true)."""
    headers = {"Authorization": f"Bearer {access_token}"}
    params = {"part": "id", "mine": "true"}
    with httpx.Client(timeout=15.0) as client:
        resp = client.get(CHANNELS_MINE_URL, headers=headers, params=params)
    if resp.status_code != 200:
        return None
    data = resp.json()
    items = data.get("items") or []
    if not items:
        return None
    return items[0].get("id")


def query_report(
    access_token: str,
    *,
    ids: str = "channel==MINE",
    start_date: str,
    end_date: str,
    metrics: str = "views,subscribersGained,estimatedMinutesWatched",
    dimensions: str = "day",
) -> dict:
    """
    Chama YouTube Analytics API reports.query.
    start_date/end_date: YYYY-MM-DD.
    Retorna o JSON da API (keys: kind, columnHeaders, rows).
    """
    headers = {"Authorization": f"Bearer {access_token}"}
    params = {
        "ids": ids,
        "startDate": start_date,
        "endDate": end_date,
        "metrics": metrics,
        "dimensions": dimensions,
    }
    with httpx.Client(timeout=30.0) as client:
        resp = client.get(REPORTS_URL, headers=headers, params=params)
    if resp.status_code != 200:
        try:
            err = resp.json()
            msg = err.get("error", {}).get("message", resp.text)
        except Exception:
            msg = resp.text
        if resp.status_code == 403:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Sem permissão para YouTube Analytics. Faça login novamente com Google e aceite os escopos do YouTube.",
            )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"YouTube Analytics API: {msg}",
        )
    return resp.json()


def get_channel_analytics_summary(
    user: User,
    db: Session,
    *,
    last_days: int = 30,
) -> dict:
    """
    Retorna resumo de analytics do canal do usuário (views totais, views últimos 7 dias,
    inscritos ganhos, série por dia para gráficos).
    Só funciona para o canal do próprio usuário (conta Google conectada).
    """
    token = get_valid_google_token(user, db)
    channel_id = get_my_youtube_channel_id(token)
    if not channel_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Nenhum canal do YouTube vinculado a esta conta Google.",
        )

    end = datetime.now(timezone.utc).date()
    start_all = end - timedelta(days=last_days)
    start_7 = end - timedelta(days=7)
    start_date_all = start_all.isoformat()
    end_date = end.isoformat()
    start_date_7 = start_7.isoformat()

    # Relatório por dia (para gráficos e totais)
    report = query_report(
        token,
        ids=f"channel=={channel_id}",
        start_date=start_date_all,
        end_date=end_date,
        metrics="views,subscribersGained,estimatedMinutesWatched",
        dimensions="day",
    )
    rows = report.get("rows") or []
    column_headers = [h.get("name", "").lower() for h in report.get("columnHeaders", [])]

    # Mapear colunas: normalmente day, views, subscribersgained, estimatedminuteswatched
    def get_val(row: list, name: str) -> float:
        try:
            idx = column_headers.index(name)
            return float(row[idx]) if idx < len(row) else 0
        except (ValueError, TypeError):
            return 0

    total_views = sum(get_val(r, "views") for r in rows)
    total_subscribers_gained = sum(get_val(r, "subscribersgained") for r in rows)
    total_estimated_minutes = sum(get_val(r, "estimatedminuteswatched") for r in rows)

    # Views e inscritos ganhos nos últimos 7 dias
    views_last_7 = 0
    subscribers_gained_last_7 = 0
    for r in rows:
        day_str = r[0] if r else ""
        if day_str >= start_date_7:
            views_last_7 += get_val(r, "views")
            subscribers_gained_last_7 += get_val(r, "subscribersgained")

    # Série por dia para gráficos (formato: [{ date, views, subscribersGained }])
    chart_data = []
    for r in rows:
        day_str = r[0] if r else ""
        chart_data.append({
            "date": day_str,
            "views": int(get_val(r, "views")),
            "subscribersGained": int(get_val(r, "subscribersgained")),
            "estimatedMinutesWatched": int(get_val(r, "estimatedminuteswatched")),
        })

    return {
        "channelId": channel_id,
        "totalViews": int(total_views),
        "viewsLast7Days": int(views_last_7),
        "subscribersGainedTotal": int(total_subscribers_gained),
        "subscribersGainedLast7Days": int(subscribers_gained_last_7),
        "estimatedMinutesWatched": int(total_estimated_minutes),
        "chartData": chart_data,
        "startDate": start_date_all,
        "endDate": end_date,
    }
