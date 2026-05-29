"""Testes de normalização e deteção de idioma no índice discovery."""

from app.utils.discovery_content_language import (
    detect_language_from_title,
    normalize_content_language,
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


def test_resolve_priority_api_over_title():
    assert (
        resolve_content_language(
            api_language="en",
            title="Como ganhar dinheiro no YouTube",
            country="BR",
        )
        == "en"
    )


def test_resolve_country_hint():
    assert resolve_content_language(api_language=None, title="XYZ 123", country="BR") == "pt"
