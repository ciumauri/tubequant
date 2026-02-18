"""API endpoints para gerenciamento de LLMs com BYOK."""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
from datetime import datetime

from app.api.dependencies import get_current_user
from app.models.user import User
from app.services.hybrid_llm_service import HybridLLMService
from app.core.database import get_db

router = APIRouter(prefix="/api/llm")


# Schemas Pydantic
class LLMProviderSchema(BaseModel):
    name: str
    display_name: str
    models: List[str]
    max_tokens: int
    supports_streaming: bool
    supports_functions: bool


class LLMConfigCreate(BaseModel):
    provider: str = Field(..., description="Provider name (openai, gemini, groq, anthropic)")
    api_key: str = Field(..., description="API key for the provider")
    model: str = Field(..., description="Model name")
    custom_settings: Optional[Dict[str, Any]] = None


class LLMConfigResponse(BaseModel):
    id: str
    provider: str
    display_name: str
    model: str
    available_models: List[str]
    custom_settings: Optional[Dict[str, Any]]
    last_used_at: Optional[datetime]
    created_at: datetime


class ContentGenerationRequest(BaseModel):
    prompt: str = Field(..., description="Prompt for content generation")
    request_type: str = Field(default="general", description="Type of request")
    provider: Optional[str] = Field(None, description="Specific provider to use")
    model: Optional[str] = Field(None, description="Specific model to use")
    max_tokens: Optional[int] = Field(None, description="Maximum tokens to generate")
    temperature: float = Field(default=0.7, ge=0.0, le=2.0, description="Generation temperature")


class ContentGenerationResponse(BaseModel):
    content: str
    provider: str
    model: str
    tokens_used: int
    response_time_ms: int
    cost_usd: str


def get_llm_service(db, encryption_key: str = "your-encryption-key-change-in-production"):
    """Dependency para obter serviço LLM."""
    return HybridLLMService(db, encryption_key)


@router.get("/providers", response_model=List[LLMProviderSchema])
def get_available_providers(
    current_user: User = Depends(get_current_user),
    db = Depends(get_db),
    llm_service: HybridLLMService = Depends(lambda db: get_llm_service(db))
):
    """
    Retorna lista de provedores LLM disponíveis.
    """
    try:
        providers = llm_service.get_available_providers()
        return [LLMProviderSchema(**provider) for provider in providers]
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error fetching providers: {str(e)}"
        )


@router.post("/configs", response_model=LLMConfigResponse)
def create_llm_config(
    config_data: LLMConfigCreate,
    current_user: User = Depends(get_current_user),
    db = Depends(get_db),
    llm_service: HybridLLMService = Depends(lambda db: get_llm_service(db))
):
    """
    Cria ou atualiza configuração de LLM do usuário.
    """
    try:
        config = llm_service.save_user_llm_config(
            user_id=str(current_user.id),
            provider=config_data.provider,
            api_key=config_data.api_key,
            model=config_data.model,
            custom_settings=config_data.custom_settings
        )
        
        # Obter informações do provedor
        providers = llm_service.get_available_providers()
        provider_info = next((p for p in providers if p["name"] == config_data.provider), {})
        
        return LLMConfigResponse(
            id=str(config.id),
            provider=config.provider_id,
            display_name=provider_info.get("display_name", config.provider_id),
            model=config.model_name,
            available_models=provider_info.get("models", []),
            custom_settings=config.custom_settings,
            last_used_at=config.last_used_at,
            created_at=config.created_at
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Error saving LLM config: {str(e)}"
        )


@router.get("/configs", response_model=List[LLMConfigResponse])
def get_user_llm_configs(
    current_user: User = Depends(get_current_user),
    db = Depends(get_db),
    llm_service: HybridLLMService = Depends(lambda db: get_llm_service(db))
):
    """
    Retorna configurações LLM do usuário.
    """
    try:
        configs = llm_service.get_user_llm_configs(str(current_user.id))
        return [LLMConfigResponse(**config) for config in configs]
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error fetching LLM configs: {str(e)}"
        )


@router.delete("/configs/{config_id}")
def delete_llm_config(
    config_id: str,
    current_user: User = Depends(get_current_user),
    db = Depends(get_db),
    llm_service: HybridLLMService = Depends(lambda db: get_llm_service(db))
):
    """
    Remove configuração LLM do usuário.
    """
    try:
        success = llm_service.delete_user_llm_config(str(current_user.id), config_id)
        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="LLM config not found"
            )
        
        return {"message": "LLM config deleted successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error deleting LLM config: {str(e)}"
        )


@router.post("/generate", response_model=ContentGenerationResponse)
def generate_content(
    request_data: ContentGenerationRequest,
    current_user: User = Depends(get_current_user),
    db = Depends(get_db),
    llm_service: HybridLLMService = Depends(lambda db: get_llm_service(db))
):
    """
    Gera conteúdo usando LLM configurada do usuário.
    """
    try:
        result = llm_service.generate_content(
            user_id=str(current_user.id),
            prompt=request_data.prompt,
            request_type=request_data.request_type,
            provider=request_data.provider,
            model=request_data.model,
            max_tokens=request_data.max_tokens,
            temperature=request_data.temperature
        )
        
        return ContentGenerationResponse(**result)
        
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error generating content: {str(e)}"
        )


@router.get("/usage-stats")
def get_usage_stats(
    days: int = Query(default=30, ge=1, le=365, description="Period in days"),
    current_user: User = Depends(get_current_user),
    db = Depends(get_db),
    llm_service: HybridLLMService = Depends(lambda db: get_llm_service(db))
):
    """
    Retorna estatísticas de uso das LLMs do usuário.
    """
    try:
        stats = llm_service.get_usage_stats(str(current_user.id), days)
        return {
            "stats": stats,
            "retrieved_at": datetime.utcnow().isoformat()
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error fetching usage stats: {str(e)}"
        )


@router.post("/test-connection")
def test_llm_connection(
    config_data: LLMConfigCreate,
    current_user: User = Depends(get_current_user),
    db = Depends(get_db),
    llm_service: HybridLLMService = Depends(lambda db: get_llm_service(db))
):
    """
    Testa conexão com provedor LLM sem salvar configuração.
    """
    try:
        # Testar geração simples
        result = llm_service.generate_content(
            user_id=str(current_user.id),
            prompt="Hello! This is a connection test. Please respond with 'Connection successful!'",
            request_type="connection_test",
            provider=config_data.provider,
            model=config_data.model,
            max_tokens=50,
            temperature=0.1
        )
        
        return {
            "success": True,
            "provider": config_data.provider,
            "model": config_data.model,
            "test_response": result["content"],
            "response_time_ms": result["response_time_ms"],
            "cost_usd": result["cost_usd"]
        }
        
    except Exception as e:
        return {
            "success": False,
            "provider": config_data.provider,
            "model": config_data.model,
            "error": str(e)
        }


# Endpoints específicos para o Starter AI
@router.post("/generate-script")
def generate_video_script(
    niche: str = Query(..., description="Video niche"),
    subniche: str = Query(..., description="Video subniche"),
    duration_minutes: int = Query(default=10, description="Target duration in minutes"),
    style: str = Query(default="educational", description="Video style"),
    current_user: User = Depends(get_current_user),
    db = Depends(get_db),
    llm_service: HybridLLMService = Depends(lambda db: get_llm_service(db))
):
    """
    Gera script para vídeo usando LLM do usuário.
    """
    try:
        prompt = f"""
        Generate a {duration_minutes}-minute YouTube video script about {subniche} in the {niche} niche.
        Style: {style}
        
        Please include:
        1. Hook (first 30 seconds)
        2. Main content structure
        3. Key points to cover
        4. Call to action
        5. Suggested title ideas
        
        Format the script clearly with timestamps and speaker notes.
        """
        
        result = llm_service.generate_content(
            user_id=str(current_user.id),
            prompt=prompt,
            request_type="script_generation",
            max_tokens=2000,
            temperature=0.7
        )
        
        return {
            "script": result["content"],
            "metadata": {
                "niche": niche,
                "subniche": subniche,
                "duration_minutes": duration_minutes,
                "style": style,
                "provider": result["provider"],
                "model": result["model"],
                "tokens_used": result["tokens_used"],
                "cost_usd": result["cost_usd"]
            }
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error generating script: {str(e)}"
        )


@router.post("/generate-titles")
def generate_video_titles(
    topic: str = Query(..., description="Video topic"),
    niche: str = Query(..., description="Video niche"),
    count: int = Query(default=5, ge=1, le=20, description="Number of titles to generate"),
    current_user: User = Depends(get_current_user),
    db = Depends(get_db),
    llm_service: HybridLLMService = Depends(lambda db: get_llm_service(db))
):
    """
    Gera títulos para vídeo usando LLM do usuário.
    """
    try:
        prompt = f"""
        Generate {count} compelling YouTube video titles about "{topic}" in the {niche} niche.
        
        Follow these best practices:
        1. Keep titles under 60 characters when possible
        2. Use numbers and emotional triggers
        3. Include relevant keywords
        4. Create curiosity
        5. Be specific and value-driven
        
        Format as a numbered list.
        """
        
        result = llm_service.generate_content(
            user_id=str(current_user.id),
            prompt=prompt,
            request_type="title_generation",
            max_tokens=500,
            temperature=0.8
        )
        
        return {
            "titles": result["content"],
            "metadata": {
                "topic": topic,
                "niche": niche,
                "count_requested": count,
                "provider": result["provider"],
                "model": result["model"],
                "tokens_used": result["tokens_used"],
                "cost_usd": result["cost_usd"]
            }
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error generating titles: {str(e)}"
        )
