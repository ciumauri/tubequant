"""API endpoints para gerenciamento de LLMs com BYOK."""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
from datetime import datetime
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.models.user import User
from app.services.hybrid_llm_service import HybridLLMService
from app.core.database import get_db

router = APIRouter(prefix="/api/llm")


# Schemas Pydantic
class LLMModelSchema(BaseModel):
    name: str
    free: bool


class LLMProviderSchema(BaseModel):
    name: str
    display_name: str
    models: List[LLMModelSchema]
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


class LLMConfigWithKeyResponse(LLMConfigResponse):
    api_key: str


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


class ScriptGenerationRequest(BaseModel):
    niche: str = Field(..., description="Main niche")
    subniche: str = Field(..., description="Specific subniche")
    duration_minutes: int = Field(default=10, ge=1, le=60, description="Video duration in minutes")
    target_audience: Optional[str] = Field(None, description="Target audience")
    key_points: Optional[List[str]] = Field(None, description="Key points to include")


class TitleGenerationRequest(BaseModel):
    topic: str = Field(..., description="Video topic")
    niche: str = Field(..., description="Niche category")
    target_audience: Optional[str] = Field(None, description="Target audience")
    keywords: Optional[List[str]] = Field(None, description="Keywords to include")


def get_llm_service(db, encryption_key: str = None):
    """Dependency para obter serviço LLM."""
    from app.core.config import settings
    key = encryption_key or settings.encryption_key or "default-encryption-key-change-in-production"
    return HybridLLMService(db, key)


@router.get("/providers", response_model=List[LLMProviderSchema])
def get_available_providers(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Retorna lista de provedores LLM disponíveis.
    """
    try:
        llm_service = get_llm_service(db)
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
    db: Session = Depends(get_db)
):
    """
    Cria ou atualiza configuração de LLM do usuário.
    """
    try:
        llm_service = get_llm_service(db)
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
            available_models=[model["name"] for model in provider_info.get("models", [])],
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
    db: Session = Depends(get_db)
):
    """
    Retorna configurações LLM do usuário.
    """
    try:
        llm_service = get_llm_service(db)
        configs = llm_service.get_user_llm_configs(str(current_user.id))
        return [LLMConfigResponse(**config) for config in configs]
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error fetching LLM configs: {str(e)}"
        )


@router.get("/configs/{config_id}/key", response_model=LLMConfigWithKeyResponse)
def get_llm_config_key(
    config_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Retorna configuração LLM do usuário incluindo a API key.
    Use com cuidado - apenas quando necessário para exibição ao usuário.
    """
    try:
        llm_service = get_llm_service(db)
        configs = llm_service.get_user_llm_configs(str(current_user.id))
        
        # Encontrar a configuração específica
        config = next((c for c in configs if c["id"] == config_id), None)
        if not config:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="LLM config not found"
            )
        
        # Buscar a chave descriptografada do serviço
        api_key = llm_service.get_user_api_key(str(current_user.id), config_id)
        
        # Retornar com a chave incluída
        return LLMConfigWithKeyResponse(
            id=config["id"],
            provider=config["provider"],
            display_name=config["display_name"],
            model=config["model"],
            available_models=config["available_models"],
            custom_settings=config["custom_settings"],
            last_used_at=config["last_used_at"],
            created_at=config["created_at"],
            api_key=api_key
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error fetching LLM config key: {str(e)}"
        )


@router.delete("/configs/{config_id}")
def delete_llm_config(
    config_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Remove configuração LLM do usuário.
    """
    try:
        llm_service = get_llm_service(db)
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
    db: Session = Depends(get_db)
):
    """
    Gera conteúdo usando LLM configurada do usuário.
    """
    try:
        llm_service = get_llm_service(db)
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


@router.get("/usage", response_model=Dict[str, Any])
def get_llm_usage(
    days: int = Query(default=30, ge=1, le=365, description="Period in days"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Retorna estatísticas de uso das LLMs do usuário.
    """
    try:
        llm_service = get_llm_service(db)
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
    db: Session = Depends(get_db)
):
    """
    Testa conexão com provedor LLM sem salvar configuração.
    """
    try:
        llm_service = get_llm_service(db)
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
@router.post("/generate-script", response_model=Dict[str, Any])
def generate_video_script(
    request_data: ScriptGenerationRequest,
    style: str = Query(default="educational", description="Video style"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Gera script para vídeo usando LLM do usuário.
    """
    try:
        llm_service = get_llm_service(db)
        prompt = f"""
        Generate a {request_data.duration_minutes}-minute YouTube video script about {request_data.subniche} in the {request_data.niche} niche.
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
                "niche": request_data.niche,
                "subniche": request_data.subniche,
                "duration_minutes": request_data.duration_minutes,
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


@router.post("/generate-titles", response_model=List[str])
def generate_video_titles(
    request_data: TitleGenerationRequest,
    count: int = Query(default=5, ge=1, le=20, description="Number of titles to generate"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Gera títulos para vídeo usando LLM do usuário.
    """
    try:
        llm_service = get_llm_service(db)
        prompt = f"""
        Generate {count} compelling YouTube video titles about "{request_data.topic}" in the {request_data.niche} niche.
        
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
