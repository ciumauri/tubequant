"""Testes de normalização e deteção de idioma no índice discovery."""

from app.utils.discovery_content_language import (
    detect_language_from_title,
    normalize_content_language,
    prefer_localized_video_title,
    resolve_content_language,
)


def test_normalize_youtube_codes():
    assert normalize_content_language("pt-BR") == "pt"
    assert normalize_content_language("en-US") == "en"
    assert normalize_content_language("es-419") == "es"
    assert normalize_content_language("ja") == "ja"
    assert normalize_content_language("") is None


def test_detect_from_script():
    assert detect_language_from_title("Как заработать на YouTube") == "ru"
    assert detect_language_from_title("日本語のタイトルです") == "ja"
    assert detect_language_from_title("한국어 제목") == "ko"
    assert detect_language_from_title("বাংলা ভিডিও") == "bn"


def test_detect_latin_pt_es_en():
    assert detect_language_from_title("Como ganhar dinheiro no YouTube sem aparecer") == "pt"
    assert detect_language_from_title("Cómo ganar dinero en YouTube sin mostrar la cara") == "es"
    assert detect_language_from_title("How to make money on YouTube without showing your face") == "en"


def test_resolve_title_strong_over_api_en_on_br():
    assert (
        resolve_content_language(
            api_language="en",
            title="Como ganhar dinheiro no YouTube",
            country="BR",
        )
        == "pt"
    )
    assert (
        resolve_content_language(
            api_language="en",
            title="Trump não aposta em quem está em risco | Trevisan",
            country="BR",
        )
        == "pt"
    )


def test_resolve_api_en_when_title_clearly_english():
    assert (
        resolve_content_language(
            api_language="en",
            title="How to make money on YouTube without showing your face",
            country="BR",
        )
        == "en"
    )


def test_prefer_scraper_pt_title_over_api_en():
    pt_title = "Trump não aposta em quem está em risco | Trevisan"
    en_title = "Trump's warm reception of Flávio Bolsonaro could hinder trade"
    assert (
        prefer_localized_video_title(pt_title, en_title, country="BR")
        == pt_title
    )


def test_resolve_country_hint():
    assert resolve_content_language(api_language=None, title="XYZ 123", country="BR") == "pt"
