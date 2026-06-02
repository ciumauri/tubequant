"""Classificação faceless via YouTube API + LLM interno (sem PicoClaw)."""

import json
from unittest.mock import AsyncMock, MagicMock, patch

from app.models.llm_config import UserLLMConfig
from app.models.user import User
from app.services.discovery_faceless_llm import (
    _parse_faceless_llm_response,
    classify_faceless_with_llm,
    fetch_and_classify_channel_faceless,
    resolve_discovery_llm_user_id,
)


def test_parse_faceless_llm_response():
    assert _parse_faceless_llm_response('{"is_faceless": true}') is True
    assert _parse_faceless_llm_response('{"is_faceless": false}') is False
    assert _parse_faceless_llm_response("no json") is None


def test_resolve_discovery_llm_user_id_from_config(db_session, monkeypatch):
    from app.core import config as cfg_mod

    monkeypatch.setattr(cfg_mod.settings, "discovery_faceless_llm_user_id", "explicit-uid")
    assert resolve_discovery_llm_user_id(db_session) == "explicit-uid"


def test_resolve_discovery_llm_user_id_first_byok(db_session, monkeypatch):
    from app.core import config as cfg_mod

    monkeypatch.setattr(cfg_mod.settings, "discovery_faceless_llm_user_id", "")
    u = User(email="byok@example.com", password_hash="x")
    db_session.add(u)
    db_session.flush()
    db_session.add(
        UserLLMConfig(
            user_id=u.id,
            provider_id="gemini",
            api_key="enc",
            model_name="gemini-2.0-flash",
            is_active=True,
            sort_order=0,
        )
    )
    db_session.commit()
    assert resolve_discovery_llm_user_id(db_session) == str(u.id)


@patch("app.api.llm.get_llm_service")
def test_classify_faceless_with_llm(mock_get_llm, db_session):
    mock_llm = MagicMock()
    mock_llm.generate_content.return_value = {
        "content": json.dumps({"is_faceless": True, "confidence": 0.9}),
    }
    mock_get_llm.return_value = mock_llm
    verdict = classify_faceless_with_llm(
        db_session,
        user_id="user-1",
        channel_id="UCtest123",
        metadata={
            "title": "Bright Facts",
            "description": "Educational animation channel",
            "topic_categories": ["https://en.wikipedia.org/wiki/Knowledge"],
            "videos": [{"title": "10 mysteries of space"}],
        },
    )
    assert verdict is True
    mock_llm.generate_content.assert_called_once()
    assert mock_llm.generate_content.call_args.kwargs["request_type"] == "discovery_faceless_classification"


@patch("app.services.discovery_faceless_llm.classify_faceless_with_llm")
@patch("app.services.discovery_faceless_llm.asyncio.run")
@patch("app.services.discovery_faceless_llm.resolve_discovery_llm_user_id")
def test_fetch_and_classify_channel_faceless(mock_uid, mock_run, mock_llm, db_session, monkeypatch):
    from app.core import config as cfg_mod

    monkeypatch.setattr(cfg_mod.settings, "youtube_api_key", "fake-youtube-key-12345")
    mock_uid.return_value = "user-1"
    mock_run.return_value = {
        "title": "Canal X",
        "description": "Curiosidades",
        "topic_categories": [],
        "videos": [],
    }
    mock_llm.return_value = False
    assert (
        fetch_and_classify_channel_faceless(db_session, "UCabc", cache_samples=[("vlog", "Jane")])
        is False
    )
