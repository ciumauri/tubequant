"""
Testes de use cases do módulo de áudio.
"""
from unittest.mock import MagicMock

import pytest

from app.audio.application.use_cases.generate_narration_use_case import GenerateNarrationUseCase
from app.audio.domain import AudioProviderError


def test_execute_calls_provider_correctly():
    """Use case chama o provider com parâmetros corretos."""
    mock_provider = MagicMock()
    mock_provider.generate_audio.return_value = "/tmp/storage/audio/narration_abc.mp3"

    use_case = GenerateNarrationUseCase(providers={"elevenlabs": mock_provider})

    result = use_case.execute(
        provider_name="elevenlabs",
        text="Hello World",
        credentials={"api_key": "test-key"},
        settings={"voice_id": "adam"},
    )

    assert result == "/tmp/storage/audio/narration_abc.mp3"
    mock_provider.generate_audio.assert_called_once()
    call_args = mock_provider.generate_audio.call_args
    assert call_args[0][0] == "Hello World"
    assert call_args[0][1] == {"api_key": "test-key"}
    assert call_args[0][2]["voice_id"] == "adam"


def test_execute_raises_for_invalid_provider():
    """Use case levanta ValueError para provider inválido."""
    use_case = GenerateNarrationUseCase(providers={})

    with pytest.raises(ValueError, match="não suportado"):
        use_case.execute("invalid", "text", {}, {})


def test_execute_raises_for_empty_text():
    """Use case levanta ValueError para texto vazio."""
    mock_provider = MagicMock()
    use_case = GenerateNarrationUseCase(providers={"elevenlabs": mock_provider})

    with pytest.raises(ValueError, match="não pode estar vazio"):
        use_case.execute("elevenlabs", "", {}, {})

    with pytest.raises(ValueError, match="não pode estar vazio"):
        use_case.execute("elevenlabs", "   ", {}, {})


def test_execute_propagates_audio_provider_error():
    """Use case propaga AudioProviderError do provider."""
    mock_provider = MagicMock()
    mock_provider.generate_audio.side_effect = AudioProviderError("API quota exceeded", provider="elevenlabs")

    use_case = GenerateNarrationUseCase(providers={"elevenlabs": mock_provider})

    with pytest.raises(AudioProviderError, match="quota"):
        use_case.execute("elevenlabs", "Hello", {"api_key": "x"}, {})


def test_execute_single_chunk_calls_provider():
    """execute_single_chunk gera áudio para um único trecho sem dividir."""
    mock_provider = MagicMock()
    mock_provider.generate_audio.return_value = "/tmp/out_part.mp3"

    use_case = GenerateNarrationUseCase(providers={"elevenlabs": mock_provider})

    result = use_case.execute_single_chunk(
        provider_name="elevenlabs",
        text="One sentence only.",
        credentials={"api_key": "key"},
        settings={"voice_id": "v1"},
        output_path="/tmp/out_part.mp3",
    )

    assert result == "/tmp/out_part.mp3"
    mock_provider.generate_audio.assert_called_once()
    call_args = mock_provider.generate_audio.call_args[0]
    assert call_args[0] == "One sentence only."
    assert call_args[3] == "/tmp/out_part.mp3"


def test_execute_single_chunk_raises_for_invalid_provider():
    """execute_single_chunk levanta ValueError para provider inválido."""
    use_case = GenerateNarrationUseCase(providers={})

    with pytest.raises(ValueError, match="não suportado"):
        use_case.execute_single_chunk("invalid", "text", {}, {}, "/tmp/out.mp3")


def test_execute_single_chunk_raises_for_empty_text():
    """execute_single_chunk levanta ValueError para texto vazio."""
    mock_provider = MagicMock()
    use_case = GenerateNarrationUseCase(providers={"elevenlabs": mock_provider})

    with pytest.raises(ValueError, match="não pode estar vazio"):
        use_case.execute_single_chunk("elevenlabs", "", {}, {}, "/tmp/out.mp3")
