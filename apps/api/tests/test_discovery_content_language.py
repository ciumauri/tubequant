"""Idioma do vídeo = metadados YouTube (sem heurística latim / país)."""

from app.utils.discovery_content_language import (
    detect_script_language_from_title,
    language_from_channel_snippet,
    language_from_youtube_snippet,
    normalize_content_language,
    prefer_localized_video_title,
    resolve_content_language,
)


def test_normalize_youtube_codes():
    assert normalize_content_language("pt-BR") == "pt"
    assert normalize_content_language("fr-FR") == "fr"
    assert normalize_content_language("fr") == "fr"
    assert normalize_content_language("und") is None


def test_language_from_channel_snippet():
    assert language_from_channel_snippet({"defaultLanguage": "fr"}) == "fr"


def test_resolve_falls_back_to_channel_language():
    assert (
        resolve_content_language(
            api_language=None,
            title="Some generic title",
            channel_default_language="fr",
        )
        == "fr"
    )


def test_language_from_youtube_snippet_french():
    sn = {
        "defaultAudioLanguage": "fr",
        "defaultLanguage": "en",
    }
    assert language_from_youtube_snippet(sn) == "fr"


def test_language_from_snippet_prefers_audio():
    sn = {"defaultAudioLanguage": "hi", "defaultLanguage": "en"}
    assert language_from_youtube_snippet(sn) == "hi"


def test_resolve_uses_api_not_country():
    assert (
        resolve_content_language(
            api_language="fr",
            title="Chansons à gestes pour bébé - Comptines",
            country="BR",
        )
        == "fr"
    )
    assert resolve_content_language(api_language=None, title="XYZ", country="BR") is None


def test_no_latin_guess_for_english_title():
    assert (
        resolve_content_language(
            api_language=None,
            title="How to make money on YouTube without showing your face",
        )
        is None
    )


def test_script_fallback_hindi():
    assert detect_script_language_from_title("क्या मुझे प्यार") == "hi"
    assert (
        resolve_content_language(api_language=None, title="क्या मुझे प्यार")
        == "hi"
    )


def test_prefer_scraper_pt_title_over_api_en():
    pt_title = "Trump não aposta em quem está em risco"
    en_title = "Trump's warm reception"
    assert prefer_localized_video_title(pt_title, en_title, country="BR") == pt_title
