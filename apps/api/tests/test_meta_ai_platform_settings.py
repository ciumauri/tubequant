"""platform_settings + factory Meta AI (merge com .env)."""

from __future__ import annotations

import json

from app.integrations.meta_ai_playwright.factory import get_meta_ai_generation_port
from app.services.platform_settings_service import (
    build_meta_ai_playwright_admin_response,
    get_effective_meta_ai_playwright_enabled,
    get_effective_meta_ai_storage_state_path,
    set_meta_ai_playwright_enabled,
    set_meta_ai_storage_state_path,
)


def test_db_enabled_overrides_false_env(db_session, monkeypatch):
    monkeypatch.setenv("META_AI_PLAYWRIGHT_ENABLED", "0")
    set_meta_ai_playwright_enabled(db_session, True)
    assert get_effective_meta_ai_playwright_enabled(db_session) is True


def test_db_path_overrides_env(db_session, monkeypatch, tmp_path):
    monkeypatch.setenv("META_AI_STORAGE_STATE_PATH", "/env/only.json")
    p = tmp_path / "db.json"
    p.write_text("{}")
    set_meta_ai_storage_state_path(db_session, str(p))
    assert get_effective_meta_ai_storage_state_path(db_session) == str(p)


def test_clear_path_row_falls_back_to_env(db_session, monkeypatch, tmp_path):
    env_p = tmp_path / "env.json"
    env_p.write_text("{}")
    monkeypatch.setenv("META_AI_STORAGE_STATE_PATH", str(env_p))
    db_p = tmp_path / "db.json"
    db_p.write_text("{}")
    set_meta_ai_storage_state_path(db_session, str(db_p))
    assert get_effective_meta_ai_storage_state_path(db_session) == str(db_p)
    set_meta_ai_storage_state_path(db_session, "")
    assert get_effective_meta_ai_storage_state_path(db_session) == str(env_p)


def test_factory_with_db_uses_platform_path(db_session, monkeypatch, tmp_path):
    state = tmp_path / "state.json"
    state.write_text('{"cookies":[],"origins":[]}')
    monkeypatch.setenv("META_AI_PLAYWRIGHT_ENABLED", "0")
    set_meta_ai_playwright_enabled(db_session, True)
    set_meta_ai_storage_state_path(db_session, str(state))
    port = get_meta_ai_generation_port(db=db_session)
    assert port.disponivel() is True


def test_admin_response_file_exists(db_session, tmp_path):
    state = tmp_path / "s.json"
    state.write_text("{}")
    set_meta_ai_playwright_enabled(db_session, True)
    set_meta_ai_storage_state_path(db_session, str(state))
    data = build_meta_ai_playwright_admin_response(db_session)
    assert data["storage_state_file_exists"] is True
    assert data["meta_ai_playwright_enabled"] is True
    assert data["meta_ai_storage_state_resolved_path"] == str(state.resolve())


def test_admin_meta_ai_forbidden_for_non_admin(client, auth_headers):
    r = client.get("/api/admin/meta-ai-playwright", headers=auth_headers)
    assert r.status_code == 403


def test_admin_meta_ai_get_and_put(client, auth_headers_admin):
    r = client.get("/api/admin/meta-ai-playwright", headers=auth_headers_admin)
    assert r.status_code == 200
    body = r.json()
    assert "meta_ai_celery_queue" in body
    assert "meta_ai_storage_state_resolved_path" in body
    assert body["documentation_repo_path"] == "docs/META_AI_PLAYWRIGHT_PROVIDER.md"
    r2 = client.put(
        "/api/admin/meta-ai-playwright",
        headers=auth_headers_admin,
        json={"meta_ai_playwright_enabled": False, "meta_ai_storage_state_path": ""},
    )
    assert r2.status_code == 200
    assert r2.json()["meta_ai_playwright_enabled"] is False


def test_admin_meta_ai_upload_storage_state_ok(db_session, client, auth_headers_admin, tmp_path):
    target = tmp_path / "uploaded.json"
    set_meta_ai_playwright_enabled(db_session, True)
    set_meta_ai_storage_state_path(db_session, str(target))
    payload = json.dumps({"cookies": [], "origins": []}).encode("utf-8")
    r = client.post(
        "/api/admin/meta-ai-playwright/storage-state",
        headers=auth_headers_admin,
        files={"file": ("session.json", payload, "application/json")},
    )
    assert r.status_code == 200
    assert r.json()["storage_state_file_exists"] is True
    assert target.is_file()


def test_admin_meta_ai_upload_rejects_invalid_json(client, auth_headers_admin, db_session, tmp_path):
    target = tmp_path / "bad.json"
    set_meta_ai_playwright_enabled(db_session, True)
    set_meta_ai_storage_state_path(db_session, str(target))
    r = client.post(
        "/api/admin/meta-ai-playwright/storage-state",
        headers=auth_headers_admin,
        files={"file": ("x.json", b'{"not":"playwright"}', "application/json")},
    )
    assert r.status_code == 400


def test_admin_meta_ai_upload_forbidden(client, auth_headers, db_session, tmp_path):
    target = tmp_path / "nope.json"
    set_meta_ai_playwright_enabled(db_session, True)
    set_meta_ai_storage_state_path(db_session, str(target))
    r = client.post(
        "/api/admin/meta-ai-playwright/storage-state",
        headers=auth_headers,
        files={"file": ("s.json", b'{"cookies":[],"origins":[]}', "application/json")},
    )
    assert r.status_code == 403
