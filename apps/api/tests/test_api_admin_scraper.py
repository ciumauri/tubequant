"""Testes dos endpoints admin de scrapers: status, runs, interval, toggle, run-now."""
import pytest
from fastapi import status

from app.models.user import User, UserRole
from app.core.auth import get_password_hash

YOUTUBE_TRENDING = "youtube_trending_scraper"


@pytest.fixture
def admin_user(db_session):
    user = User(
        email="admin_scraper@example.com",
        password_hash=get_password_hash("admin123"),
        role=UserRole.ADMIN,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def admin_headers(client, admin_user):
    response = client.post(
        "/api/auth/login",
        json={"email": admin_user.email, "password": "admin123"},
    )
    assert response.status_code == 200
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_get_status_requires_admin(client, auth_headers):
    """GET /api/admin/scrapers/status sem ser admin retorna 403."""
    response = client.get("/api/admin/scrapers/status", headers=auth_headers)
    assert response.status_code == status.HTTP_403_FORBIDDEN


def test_get_status_ok(client, admin_headers):
    """GET /api/admin/scrapers/status com admin retorna lista."""
    response = client.get("/api/admin/scrapers/status", headers=admin_headers)
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert isinstance(data, list)
    names = [x["name"] for x in data]
    assert YOUTUBE_TRENDING in names


def test_get_runs_requires_admin(client, auth_headers):
    """GET /api/admin/scrapers/{name}/runs sem admin retorna 403."""
    response = client.get(f"/api/admin/scrapers/{YOUTUBE_TRENDING}/runs", headers=auth_headers)
    assert response.status_code == status.HTTP_403_FORBIDDEN


def test_get_runs_ok(client, admin_headers):
    """GET /api/admin/scrapers/{name}/runs retorna lista."""
    response = client.get(f"/api/admin/scrapers/{YOUTUBE_TRENDING}/runs", headers=admin_headers)
    assert response.status_code == status.HTTP_200_OK
    assert isinstance(response.json(), list)


def test_patch_interval_requires_admin(client, auth_headers):
    """PATCH interval sem admin retorna 403."""
    response = client.patch(
        f"/api/admin/scrapers/{YOUTUBE_TRENDING}/interval",
        json={"run_interval_days": 14},
        headers=auth_headers,
    )
    assert response.status_code == status.HTTP_403_FORBIDDEN


def test_patch_interval_ok(client, admin_headers, db_session):
    """PATCH interval atualiza run_interval_days."""
    client.get("/api/admin/scrapers/status", headers=admin_headers)
    response = client.patch(
        f"/api/admin/scrapers/{YOUTUBE_TRENDING}/interval",
        json={"run_interval_days": 14},
        headers=admin_headers,
    )
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["run_interval_days"] == 14
    from app.repositories.scraper_settings_repository import ScraperSettingsRepository
    repo = ScraperSettingsRepository(db_session)
    row = repo.get_by_name(YOUTUBE_TRENDING)
    assert row.run_interval_days == 14


def test_patch_interval_404(client, admin_headers):
    """PATCH interval para scraper inexistente retorna 404."""
    response = client.patch(
        "/api/admin/scrapers/unknown_scraper/interval",
        json={"run_interval_days": 7},
        headers=admin_headers,
    )
    assert response.status_code == status.HTTP_404_NOT_FOUND


def test_patch_toggle_ok(client, admin_headers, db_session):
    """PATCH toggle desabilita/habilita scraper."""
    client.get("/api/admin/scrapers/status", headers=admin_headers)
    response = client.patch(
        f"/api/admin/scrapers/{YOUTUBE_TRENDING}/toggle",
        json={"enabled": False},
        headers=admin_headers,
    )
    assert response.status_code == status.HTTP_200_OK
    assert response.json()["enabled"] is False

    response2 = client.patch(
        f"/api/admin/scrapers/{YOUTUBE_TRENDING}/toggle",
        json={"enabled": True},
        headers=admin_headers,
    )
    assert response2.status_code == status.HTTP_200_OK
    assert response2.json()["enabled"] is True


def test_run_now_requires_admin(client, auth_headers):
    """POST run-now sem admin retorna 403."""
    response = client.post(
        f"/api/admin/scrapers/{YOUTUBE_TRENDING}/run-now",
        headers=auth_headers,
    )
    assert response.status_code == status.HTTP_403_FORBIDDEN


def test_run_now_ok(client, admin_headers):
    """POST run-now executa e retorna ScraperExecutionResult."""
    response = client.post(
        f"/api/admin/scrapers/{YOUTUBE_TRENDING}/run-now",
        headers=admin_headers,
    )
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["scraper_name"] == YOUTUBE_TRENDING
    assert data["status"] in ("success", "failed", "already_running")
    assert "executed" in data
    assert "items_collected" in data


def test_run_now_404_unknown_scraper(client, admin_headers):
    """POST run-now para scraper inexistente retorna 404."""
    response = client.post(
        "/api/admin/scrapers/unknown_scraper/run-now",
        headers=admin_headers,
    )
    assert response.status_code == status.HTTP_404_NOT_FOUND
