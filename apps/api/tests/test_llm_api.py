"""Testes de integração para endpoints da API LLM."""
import pytest
from fastapi import status
from fastapi.testclient import TestClient
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime
import uuid

from app.main import app
from app.api.dependencies import get_current_user
from app.api.rate_limit import rate_limit_generation
from app.core.database import get_db
from app.models.user import User
from app.services.hybrid_llm_service import AllLLMProvidersFailedError


@pytest.fixture
def client():
    """Cliente de teste FastAPI."""
    from app.models.user import UserRole
    import uuid
    mock_user = User(
        id=uuid.uuid4(),
        email="test@example.com",
        role=UserRole.USER
    )
    app.dependency_overrides[get_current_user] = lambda: mock_user
    
    # Override do get_db para retornar um mock
    mock_db = Mock()
    app.dependency_overrides[get_db] = lambda: mock_db

    # Desativa rate limit em testes para evitar 429 ao rodar muitos testes seguidos
    app.dependency_overrides[rate_limit_generation] = lambda request=None: None
    
    yield TestClient(app)
    
    # Limpar override após o teste
    app.dependency_overrides.clear()


@pytest.fixture
def mock_user():
    """Usuário mock para autenticação."""
    from app.models.user import UserRole
    import uuid
    return User(
        id=uuid.uuid4(),
        email="test@example.com",
        role=UserRole.USER
    )


class TestScriptEngineByokLabels:
    """Rótulos do seletor de IA para roteiro (uma linha por chave BYOK)."""

    def test_build_rows_uses_display_name_and_lists_each_config(self):
        from app.api.llm import build_script_engine_byok_option_rows

        raw = [
            {
                "id": "1",
                "display_name": "Google Gemini",
                "provider": "gemini",
                "model": "gemini-2.5-flash",
                "config_name": None,
                "sort_order": 0,
                "is_enabled": True,
            },
            {
                "id": "2",
                "display_name": "Groq",
                "provider": "groq",
                "model": "llama-3.3-70b-versatile",
                "config_name": "Conta trabalho",
                "sort_order": 1,
                "is_enabled": True,
            },
        ]
        rows = build_script_engine_byok_option_rows(raw)
        assert len(rows) == 2
        assert rows[0].display_name == "Google Gemini"
        assert "Google Gemini" in rows[0].label
        assert rows[1].label.startswith("Groq")
        assert "Conta trabalho" in rows[1].label

    def test_build_rows_duplicate_same_base_label_gets_numeric_suffix(self):
        from app.api.llm import build_script_engine_byok_option_rows

        raw = [
            {
                "id": "a",
                "display_name": "Google Gemini",
                "provider": "gemini",
                "model": "gemini-2.5-flash",
                "config_name": None,
                "sort_order": 0,
                "is_enabled": True,
            },
            {
                "id": "b",
                "display_name": "Google Gemini",
                "provider": "gemini",
                "model": "gemini-2.5-flash",
                "config_name": None,
                "sort_order": 1,
                "is_enabled": True,
            },
        ]
        rows = build_script_engine_byok_option_rows(raw)
        assert len(rows) == 2
        assert rows[0].label.endswith("· 1")
        assert rows[1].label.endswith("· 2")


class TestLLMProviders:
    """Testes para endpoints de provedores LLM."""
    
    @patch('app.api.llm.get_hidden_llm_provider_ids', return_value=set())
    @patch('app.api.llm.get_llm_service')
    def test_get_available_providers_success(self, mock_get_service, mock_hidden_llm, client):
        """Testa listagem de provedores disponíveis."""
        mock_service = MagicMock()
        mock_service.get_available_providers.return_value = [
            {
                "name": "openai",
                "display_name": "OpenAI",
                "models": [{"name": "gpt-4o", "free": False}],
                "max_tokens": 128000,
                "supports_streaming": True,
                "supports_functions": True
            }
        ]
        mock_get_service.return_value = mock_service
        
        response = client.get("/api/llm/providers")
        
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) > 0
        assert "name" in data[0]
        assert "display_name" in data[0]

    @patch("app.api.llm.get_llm_service")
    def test_create_llm_config_rejects_runpod_byok(self, mock_get_service, client):
        mock_service = MagicMock()
        mock_service.create_user_llm_config.side_effect = ValueError(
            "RunPod não pode ser cadastrado como BYOK."
        )
        mock_get_service.return_value = mock_service
        res = client.post(
            "/api/llm/configs",
            json={
                "provider": "runpod",
                "api_key": "rp-test",
                "model": "runpod-qwen3-granite-dual",
            },
        )
        assert res.status_code == 400
    
    @patch('app.api.llm.get_hidden_llm_provider_ids', return_value=set())
    @patch('app.api.llm.get_llm_service')
    def test_get_available_providers_error(self, mock_get_service, mock_hidden_llm, client):
        """Testa tratamento de erro ao buscar provedores."""
        mock_service = MagicMock()
        mock_service.get_available_providers.side_effect = Exception("Database error")
        mock_get_service.return_value = mock_service
        
        response = client.get("/api/llm/providers")
        
        assert response.status_code == 500


class TestLLMConfigs:
    """Testes para endpoints de configuração LLM."""
    
    @patch('app.api.llm.get_llm_service')
    def test_create_llm_config_success(self, mock_get_service, client):
        """Testa criação de configuração LLM."""
        mock_service = MagicMock()
        mock_config = Mock()
        mock_config.id = uuid.uuid4()
        mock_config.provider_id = "openai"
        mock_config.model_name = "gpt-4o"
        mock_config.custom_settings = None
        mock_config.config_name = "Minha OpenAI"
        mock_config.sort_order = 0
        mock_config.last_used_at = None
        mock_config.created_at = datetime.utcnow()
        
        mock_service.create_user_llm_config.return_value = mock_config
        mock_service.get_available_providers.return_value = [
            {
                "name": "openai",
                "display_name": "OpenAI",
                "models": [{"name": "gpt-4o", "free": False}]
            }
        ]
        mock_get_service.return_value = mock_service
        
        config_data = {
            "provider": "openai",
            "api_key": "sk-test1234567890",
            "model": "gpt-4o",
            "custom_settings": None
        }
        
        response = client.post("/api/llm/configs", json=config_data)
        
        assert response.status_code == 200
        data = response.json()
        assert "id" in data
        assert data["provider"] == "openai"
        assert data["model"] == "gpt-4o"
    
    @patch('app.api.llm.get_llm_service')
    def test_create_llm_config_error(self, mock_get_service, client):
        """Testa tratamento de erro ao criar configuração."""
        mock_service = MagicMock()
        mock_service.create_user_llm_config.side_effect = ValueError("Invalid API key")
        mock_get_service.return_value = mock_service
        
        config_data = {
            "provider": "openai",
            "api_key": "invalid",
            "model": "gpt-4o"
        }
        
        response = client.post("/api/llm/configs", json=config_data)
        
        assert response.status_code == 400
    
    @patch('app.api.llm.get_llm_service')
    def test_get_user_llm_configs_success(self, mock_get_service, client):
        """Testa listagem de configurações do usuário."""
        mock_service = MagicMock()
        mock_service.get_user_llm_configs.return_value = [
            {
                "id": str(uuid.uuid4()),
                "provider": "openai",
                "display_name": "OpenAI",
                "config_name": None,
                "model": "gpt-4o",
                "available_models": ["gpt-4o", "gpt-3.5-turbo"],
                "custom_settings": None,
                "last_used_at": None,
                "created_at": datetime.utcnow().isoformat(),
                "is_enabled": True,
                "is_primary": False,
                "sort_order": 0,
            }
        ]
        mock_get_service.return_value = mock_service
        
        response = client.get("/api/llm/configs")
        
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        if len(data) > 0:
            assert "id" in data[0]
            assert "provider" in data[0]
    
    @patch('app.api.llm.get_llm_service')
    def test_get_llm_config_key_success(self, mock_get_service, client):
        """Testa obtenção de configuração com API key."""
        config_id = str(uuid.uuid4())
        mock_service = MagicMock()
        mock_service.get_user_llm_configs.return_value = [
            {
                "id": config_id,
                "provider": "openai",
                "display_name": "OpenAI",
                "config_name": "Conta teste",
                "model": "gpt-4o",
                "available_models": ["gpt-4o"],
                "custom_settings": None,
                "last_used_at": None,
                "created_at": datetime.utcnow().isoformat(),
                "is_enabled": True,
                "is_primary": False,
                "sort_order": 0,
            }
        ]
        mock_service.get_user_api_key.return_value = "sk-test1234567890"
        mock_get_service.return_value = mock_service
        
        response = client.get(f"/api/llm/configs/{config_id}/key")
        
        assert response.status_code == 200
        data = response.json()
        assert "api_key" in data
        assert data["id"] == config_id
    
    @patch('app.api.llm.get_llm_service')
    def test_get_llm_config_key_not_found(self, mock_get_service, client):
        """Testa obtenção de configuração inexistente."""
        mock_service = MagicMock()
        mock_service.get_user_llm_configs.return_value = []
        mock_get_service.return_value = mock_service
        
        response = client.get(f"/api/llm/configs/{uuid.uuid4()}/key")
        
        assert response.status_code == 404
    
    @patch('app.api.llm.get_llm_service')
    def test_delete_llm_config_success(self, mock_get_service, client):
        """Testa exclusão de configuração LLM."""
        config_id = str(uuid.uuid4())
        mock_service = MagicMock()
        mock_service.delete_user_llm_config.return_value = True
        mock_get_service.return_value = mock_service
        
        response = client.delete(f"/api/llm/configs/{config_id}")
        
        assert response.status_code == 200
        data = response.json()
        assert "message" in data
    
    @patch('app.api.llm.get_llm_service')
    def test_delete_llm_config_not_found(self, mock_get_service, client):
        """Testa exclusão de configuração inexistente."""
        config_id = str(uuid.uuid4())
        mock_service = MagicMock()
        mock_service.delete_user_llm_config.return_value = False
        mock_get_service.return_value = mock_service
        
        response = client.delete(f"/api/llm/configs/{config_id}")
        
        assert response.status_code == 404

    @patch('app.api.llm.get_llm_service')
    def test_reorder_llm_configs_success(self, mock_get_service, client):
        """Testa PUT /configs/order para persistir prioridade BYOK."""
        mock_service = MagicMock()
        mock_get_service.return_value = mock_service
        ids = [str(uuid.uuid4()), str(uuid.uuid4())]
        response = client.put("/api/llm/configs/order", json={"ordered_ids": ids})
        assert response.status_code == 200
        assert response.json() == {"ok": True}
        mock_service.reorder_user_llm_configs.assert_called_once()
        assert mock_service.reorder_user_llm_configs.call_args[0][1] == ids

    @patch('app.api.llm.get_llm_service')
    def test_reorder_llm_configs_bad_request(self, mock_get_service, client):
        mock_service = MagicMock()
        mock_service.reorder_user_llm_configs.side_effect = ValueError("ordered_ids inválidos")
        mock_get_service.return_value = mock_service
        response = client.put(
            "/api/llm/configs/order",
            json={"ordered_ids": [str(uuid.uuid4())]},
        )
        assert response.status_code == 400


class TestLLMGeneration:
    """Testes para endpoints de geração de conteúdo."""
    
    @patch('app.api.llm.get_llm_service')
    def test_generate_content_success(self, mock_get_service, client):
        """Testa geração de conteúdo."""
        mock_service = MagicMock()
        mock_service.generate_content.return_value = {
            "content": "Generated content",
            "provider": "openai",
            "model": "gpt-4o",
            "tokens_used": 100,
            "response_time_ms": 500,
            "cost_usd": "0.001"
        }
        mock_get_service.return_value = mock_service
        
        request_data = {
            "prompt": "Generate a test content",
            "request_type": "general",
            "temperature": 0.7
        }
        
        response = client.post("/api/llm/generate", json=request_data)
        
        assert response.status_code == 200
        data = response.json()
        assert "content" in data
        assert "provider" in data
        assert "tokens_used" in data
    
    @patch('app.api.llm.get_llm_service')
    def test_generate_content_validation_error(self, mock_get_service, client):
        """Testa erro de validação na geração."""
        mock_service = MagicMock()
        mock_service.generate_content.side_effect = ValueError("No LLM config found")
        mock_get_service.return_value = mock_service
        
        request_data = {
            "prompt": "Test",
            "request_type": "general"
        }
        
        response = client.post("/api/llm/generate", json=request_data)
        
        assert response.status_code == 400

    @patch('app.api.llm.get_llm_service')
    def test_generate_content_all_providers_failed_returns_502(self, mock_get_service, client):
        """BYOK inválido ou todos falham → 502 (não 500 genérico)."""
        mock_service = MagicMock()
        mock_service.generate_content.side_effect = AllLLMProvidersFailedError(
            "Todos falharam",
            original=ValueError("401"),
            configs_tried=1,
        )
        mock_get_service.return_value = mock_service

        response = client.post(
            "/api/llm/generate",
            json={"prompt": "Test", "request_type": "general"},
        )

        assert response.status_code == 502
        assert "Todos falharam" in (response.json().get("detail") or "")
    
    @patch('app.api.llm.get_llm_service')
    def test_get_llm_usage_success(self, mock_get_service, client):
        """Testa obtenção de estatísticas de uso."""
        mock_service = MagicMock()
        mock_service.get_usage_stats.return_value = {
            "total_requests": 100,
            "total_tokens": 50000,
            "total_cost_usd": "10.50"
        }
        mock_get_service.return_value = mock_service
        
        response = client.get("/api/llm/usage?days=30")
        
        assert response.status_code == 200
        data = response.json()
        assert "stats" in data
        assert "retrieved_at" in data
    
    @patch('app.api.llm.get_llm_service')
    def test_test_llm_connection_success(self, mock_get_service, client):
        """Testa conexão com LLM."""
        mock_service = MagicMock()
        mock_service.generate_content.return_value = {
            "content": "Connection successful!",
            "provider": "openai",
            "model": "gpt-4o",
            "tokens_used": 10,
            "response_time_ms": 200,
            "cost_usd": "0.0001"
        }
        mock_get_service.return_value = mock_service
        
        config_data = {
            "provider": "openai",
            "api_key": "sk-test1234567890",
            "model": "gpt-4o"
        }
        
        response = client.post("/api/llm/test-connection", json=config_data)
        
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "provider" in data
        mock_service.generate_content.assert_called_once()
        assert mock_service.generate_content.call_args.kwargs.get("connection_test_config_id") is None

    @patch('app.api.llm.get_llm_service')
    def test_test_llm_connection_passes_config_id(self, mock_get_service, client):
        """Com config_id, o backend restringe o teste a uma linha BYOK."""
        mock_service = MagicMock()
        mock_service.generate_content.return_value = {
            "content": "ok",
            "provider": "gemini",
            "model": "gemini-2.5-flash",
            "tokens_used": 5,
            "response_time_ms": 100,
            "cost_usd": "0",
            "config_id": "abc-uuid",
        }
        mock_get_service.return_value = mock_service

        response = client.post(
            "/api/llm/test-connection",
            json={
                "provider": "gemini",
                "model": "gemini-2.5-flash",
                "config_id": "abc-uuid",
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data.get("config_id") == "abc-uuid"
        kw = mock_service.generate_content.call_args.kwargs
        assert kw.get("connection_test_config_id") == "abc-uuid"

    @patch('app.api.llm.get_llm_service')
    def test_test_llm_connection_error(self, mock_get_service, client):
        """Testa falha na conexão com LLM."""
        mock_service = MagicMock()
        mock_service.generate_content.side_effect = Exception("Connection failed")
        mock_get_service.return_value = mock_service
        
        config_data = {
            "provider": "openai",
            "api_key": "invalid",
            "model": "gpt-4o"
        }
        
        response = client.post("/api/llm/test-connection", json=config_data)
        
        assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
        data = response.json()
        assert data["success"] is False
        assert "error" in data

    @patch('app.api.llm.get_llm_service')
    def test_test_llm_connection_all_providers_failed_returns_502(self, mock_get_service, client):
        mock_service = MagicMock()
        mock_service.generate_content.side_effect = AllLLMProvidersFailedError(
            "Todos falharam",
            original=RuntimeError("quota"),
            configs_tried=1,
        )
        mock_get_service.return_value = mock_service
        response = client.post(
            "/api/llm/test-connection",
            json={"provider": "gemini", "model": "gemini-2.5-flash", "api_key": "x"},
        )
        assert response.status_code == status.HTTP_502_BAD_GATEWAY
        data = response.json()
        assert data["success"] is False
        assert data.get("configs_tried") == 1
        assert "original_error" in data


class TestStarterAIEndpoints:
    """Testes para endpoints específicos do Starter AI."""

    @pytest.fixture(autouse=True)
    def _patch_script_locale_for_mock_db(self):
        """O fixture `client` local injeta `get_db` como Mock; a whitelist de idiomas exige sessão real."""
        from app.core.script_locale_catalog import resolve_canonical_locale

        def _fake_resolve(db, raw, *, default="pt-BR"):
            if raw is None or not str(raw).strip():
                return default
            return resolve_canonical_locale(str(raw), default=default)

        with patch(
            "app.api.script_locale_access.resolve_and_check_script_locale",
            side_effect=_fake_resolve,
        ):
            yield

    @patch("app.api.llm.get_llm_service")
    def test_generate_video_script_success(self, mock_get_service, client):
        """Testa geração de script de vídeo (uma chamada LLM)."""
        mock_service = MagicMock()
        mock_service.generate_content.return_value = {
            "content": "[GANCHO]\nOi.\n[DESENVOLVIMENTO]\nCtx.\n[CONTEÚDO PRINCIPAL]\nCorpo.\n[FECHAMENTO]\nFim.\n",
            "provider": "openai",
            "model": "gpt-4o-mini",
            "tokens_used": 400,
            "response_time_ms": 900,
            "cost_usd": "0.001",
        }
        mock_get_service.return_value = mock_service

        request_data = {
            "niche": "Technology",
            "subniche": "AI",
            "duration_minutes": 10,
            "style": "educational",
            "language": "pt-br",
        }

        response = client.post("/api/llm/generate-script", json=request_data)

        assert response.status_code == 200
        data = response.json()
        assert "script" in data
        assert "metadata" in data
        assert data["metadata"].get("script_pipeline") == "single_call"
        mock_service.generate_content.assert_called_once()
    
    @patch('app.api.llm.get_llm_service')
    def test_generate_video_titles_success(self, mock_get_service, client):
        """Testa geração de títulos de vídeo."""
        mock_service = MagicMock()
        mock_service.generate_content.return_value = {
            "content": "1. Title 1\n2. Title 2\n3. Title 3",
            "provider": "openai",
            "model": "gpt-4o",
            "tokens_used": 200,
            "response_time_ms": 500,
            "cost_usd": "0.002"
        }
        mock_get_service.return_value = mock_service
        
        request_data = {
            "topic": "AI Technology",
            "niche": "Technology",
            "count": 5,
            "language": "pt-br"
        }
        
        response = client.post("/api/llm/generate-titles", json=request_data)
        
        assert response.status_code == 200
        data = response.json()
        assert "titles" in data
        assert "metadata" in data
    
    @patch('app.api.llm.get_llm_service')
    def test_generate_video_ideas_success(self, mock_get_service, client):
        """Testa geração de ideias de vídeo."""
        mock_service = MagicMock()
        mock_service.generate_content.return_value = {
            "content": "1. Idea 1\nDescription: Test description",
            "provider": "openai",
            "model": "gpt-4o",
            "tokens_used": 300,
            "response_time_ms": 800,
            "cost_usd": "0.003"
        }
        mock_get_service.return_value = mock_service
        
        request_data = {
            "niche": "Technology",
            "subniche": "AI",
            "content_type": "video",
            "count": 5,
            "language": "pt-br"
        }
        
        response = client.post("/api/llm/generate-ideas", json=request_data)
        
        assert response.status_code == 200
        data = response.json()
        assert "ideas" in data
        assert "metadata" in data
    
    @patch("app.api.llm.get_llm_service")
    def test_generate_video_script_different_languages(self, mock_get_service, client):
        """Idioma permanece nos metadados; geração é uma chamada LLM."""
        mock_service = MagicMock()
        mock_service.generate_content.return_value = {
            "content": "[GANCHO]\nx\n[DESENVOLVIMENTO]\nx\n[CONTEÚDO PRINCIPAL]\nx\n[FECHAMENTO]\nx\n",
            "provider": "p",
            "model": "m",
            "tokens_used": 1,
            "response_time_ms": 1,
            "cost_usd": "0",
        }
        mock_get_service.return_value = mock_service
        # Entrada → tag canónica do catálogo (ex.: en só como en-US / en-GB)
        for raw, expected in (("pt-pt", "pt-PT"), ("es", "es"), ("en-us", "en-US")):
            response = client.post(
                "/api/llm/generate-script",
                json={
                    "niche": "Tech",
                    "subniche": "AI",
                    "duration_minutes": 10,
                    "language": raw,
                },
            )
            assert response.status_code == 200
            assert response.json()["metadata"]["language"] == expected
    
    @patch('app.api.llm.get_llm_service')
    def test_generate_video_titles_different_languages(self, mock_get_service, client):
        """Testa geração de títulos com diferentes idiomas."""
        mock_service = Mock()
        mock_service.generate_content.return_value = {
            "content": "1. Title 1\n2. Title 2\n3. Title 3",
            "provider": "openai",
            "model": "gpt-4",
            "tokens_used": 300,
            "response_time_ms": 800,
            "cost_usd": "0.005"
        }
        mock_get_service.return_value = mock_service
        
        # Testar pt-pt
        response = client.post(
            "/api/llm/generate-titles",
            json={
                "topic": "AI",
                "niche": "Tech",
                "language": "pt-pt"
            }
        )
        assert response.status_code == 200
        
        # Testar es
        response = client.post(
            "/api/llm/generate-titles",
            json={
                "topic": "AI",
                "niche": "Tech",
                "language": "es"
            }
        )
        assert response.status_code == 200
    
    @patch('app.api.llm.get_llm_service')
    def test_generate_video_titles_no_formatted_list(self, mock_get_service, client):
        """Testa geração de títulos quando não retorna lista formatada."""
        mock_service = Mock()
        mock_service.generate_content.return_value = {
            "content": "Just a single title without formatting",
            "provider": "openai",
            "model": "gpt-4",
            "tokens_used": 100,
            "response_time_ms": 500,
            "cost_usd": "0.002"
        }
        mock_get_service.return_value = mock_service
        
        response = client.post(
            "/api/llm/generate-titles",
            json={
                "topic": "AI",
                "niche": "Tech"
            }
        )
        
        assert response.status_code == 200
        data = response.json()
        assert "titles" in data
        # Deve usar o conteúdo inteiro como título único
        assert len(data["titles"]) >= 1
    
    @patch('app.api.llm.get_llm_service')
    def test_generate_video_ideas_different_languages(self, mock_get_service, client):
        """Testa geração de ideias com diferentes idiomas."""
        mock_service = Mock()
        mock_service.generate_content.return_value = {
            "content": "1. Idea 1\nTítulo: Test\nDescrição: Test description",
            "provider": "openai",
            "model": "gpt-4",
            "tokens_used": 400,
            "response_time_ms": 900,
            "cost_usd": "0.008"
        }
        mock_get_service.return_value = mock_service
        
        # Testar pt-pt
        response = client.post(
            "/api/llm/generate-ideas",
            json={
                "niche": "Tech",
                "subniche": "AI",
                "content_type": "video",
                "language": "pt-pt"
            }
        )
        assert response.status_code == 200
        
        # Testar es
        response = client.post(
            "/api/llm/generate-ideas",
            json={
                "niche": "Tech",
                "subniche": "AI",
                "content_type": "video",
                "language": "es"
            }
        )
        assert response.status_code == 200
    
    @patch('app.api.llm.get_llm_service')
    def test_generate_video_ideas_no_formatted_content(self, mock_get_service, client):
        """Testa geração de ideias quando não retorna conteúdo formatado."""
        mock_service = Mock()
        mock_service.generate_content.return_value = {
            "content": "Just plain text without formatting",
            "provider": "openai",
            "model": "gpt-4",
            "tokens_used": 200,
            "response_time_ms": 600,
            "cost_usd": "0.004"
        }
        mock_get_service.return_value = mock_service
        
        response = client.post(
            "/api/llm/generate-ideas",
            json={
                "niche": "Tech",
                "subniche": "AI",
                "content_type": "video"
            }
        )
        
        assert response.status_code == 200
        data = response.json()
        assert "ideas" in data
        # Deve criar ideia genérica
        assert len(data["ideas"]) >= 1


class TestGenerateThumbnail:
    """Testes para POST /api/llm/generate-thumbnail (Motor E BYOK)."""

    @pytest.fixture
    def client_creator_plan(self, client):
        """Cliente com usuário que tem plano Creator (para tier Pro)."""
        from app.models.user import UserRole, SubscriptionPlan
        mock_user = User(
            id=uuid.uuid4(),
            email="creator@example.com",
            role=UserRole.USER,
            subscription_plan=SubscriptionPlan.CREATOR.value,
        )
        app.dependency_overrides[get_current_user] = lambda: mock_user
        return client

    @patch("app.api.llm.apply_text_overlay_safe_zone")
    @patch("app.api.llm.generate_thumbnail_image")
    @patch("app.api.llm._thumbnail_quota_used_today")
    @patch("app.api.llm.get_llm_service")
    def test_generate_thumbnail_success_free_tier(
        self, mock_get_llm, mock_quota, mock_gen_thumb, mock_overlay, client_creator_plan
    ):
        """Geração de thumbnail no tier Pro (plano Creator) usa chave Gemini e retorna image_url com overlay."""
        mock_llm = MagicMock()
        mock_llm.get_user_gemini_api_key.return_value = "gemini-key-byok"
        mock_llm.generate_content.return_value = {"content": "Dramatic scene about doubling your views"}
        mock_get_llm.return_value = mock_llm
        mock_quota.return_value = 0
        data_url = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
        mock_gen_thumb.return_value = (
            data_url,
            "Nano Banana 2",
            "Thumbnail prompt. Text overlay (position: upper left): WATCH NOW.",
        )
        mock_overlay.side_effect = lambda url, text, **kw: url  # devolve a mesma URL

        response = client_creator_plan.post(
            "/api/llm/generate-thumbnail",
            json={"title": "Como dobrar seus views", "niche": "YouTube"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["image_url"] == data_url
        assert data["model_used"] == "Nano Banana 2"
        assert data["tier_at_generation"] == "pro"
        assert "prompt_used" in data
        assert 'Text overlay (position: upper left' in data["prompt_used"]
        assert data.get("thumbnail_text") == "WATCH NOW"
        mock_llm.get_user_gemini_api_key.assert_called_once()
        mock_gen_thumb.assert_called_once()
        mock_overlay.assert_called_once()
        assert mock_overlay.call_args[0][1] == "WATCH NOW"

    @patch("app.api.llm.get_llm_service")
    def test_generate_thumbnail_400_when_no_gemini_key(self, mock_get_llm, client):
        """Sem chave Gemini nas configs de LLM retorna 400 BYOK."""
        mock_llm = MagicMock()
        mock_llm.get_user_gemini_api_key.return_value = None
        mock_llm.generate_content.return_value = {"content": "Dramatic scene"}
        mock_get_llm.return_value = mock_llm

        response = client.post(
            "/api/llm/generate-thumbnail",
            json={"title": "Test", "niche": "Tech"},
        )

        assert response.status_code == 400
        assert "Gemini" in response.json()["detail"] or "LLM" in response.json()["detail"]
