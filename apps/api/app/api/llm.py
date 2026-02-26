"""API endpoints para gerenciamento de LLMs com BYOK."""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
from datetime import datetime
from sqlalchemy.orm import Session
import re

from app.api.dependencies import get_current_user
from app.models.user import User
from app.services.hybrid_llm_service import HybridLLMService
from app.core.database import get_db

router = APIRouter(prefix="/api/llm")


def _sanitize_text(text: str) -> str:
    """Remove HTML e formatação markdown bruta para exibição em texto plano."""
    if not text or not isinstance(text, str):
        return text or ""
    s = text.strip()
    s = re.sub(r"<br\s*/?>", "\n", s, flags=re.I)
    s = re.sub(r"\*\*([^*]+)\*\*", r"\1", s)
    s = re.sub(r"\*([^*]+)\*", r"\1", s)
    s = re.sub(r"^#+\s*", "", s)
    return s.strip()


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
    style: Optional[str] = Field(default="educational", description="Video style")
    language: Optional[str] = Field(default="pt-br", description="Content language")
    topic: Optional[str] = Field(None, description="Video topic / idea title (for script based on an idea)")
    idea_description: Optional[str] = Field(None, description="Idea description (for script based on an idea)")
    target_audience: Optional[str] = Field(None, description="Target audience")
    key_points: Optional[List[str]] = Field(None, description="Key points to include")
    provider: Optional[str] = Field(None, description="LLM provider")
    model: Optional[str] = Field(None, description="LLM model")
    max_tokens: Optional[int] = Field(default=2000, description="Max tokens")
    temperature: Optional[float] = Field(default=0.7, description="Temperature")


class TitleGenerationRequest(BaseModel):
    topic: str = Field(..., description="Video topic")
    niche: str = Field(..., description="Niche category")
    subniche: Optional[str] = Field(None, description="Specific subniche (optional)")
    target_audience: Optional[str] = Field(None, description="Target audience")
    keywords: Optional[List[str]] = Field(None, description="Keywords to include")
    count: Optional[int] = Field(default=5, ge=1, le=10, description="Number of titles")
    language: Optional[str] = Field(default="pt-br", description="Content language")
    provider: Optional[str] = Field(None, description="LLM provider")
    model: Optional[str] = Field(None, description="LLM model")
    max_tokens: Optional[int] = Field(default=1000, description="Max tokens")
    temperature: Optional[float] = Field(default=0.8, description="Temperature")


class IdeaGenerationRequest(BaseModel):
    niche: str = Field(..., description="Main niche")
    subniche: str = Field(..., description="Specific subniche")
    content_type: str = Field(..., description="Content type (video, series, shorts, etc)")
    target_audience: Optional[str] = Field(None, description="Target audience")
    count: Optional[int] = Field(default=5, ge=1, le=10, description="Number of ideas")
    language: Optional[str] = Field(default="pt-br", description="Content language")
    provider: Optional[str] = Field(None, description="LLM provider")
    model: Optional[str] = Field(None, description="LLM model")
    max_tokens: Optional[int] = Field(default=1500, description="Max tokens")
    temperature: Optional[float] = Field(default=0.9, description="Temperature")


def get_llm_service(db, encryption_key: str = None):
    """Dependency para obter serviço LLM."""
    from app.core.config import settings
    key = encryption_key or settings.encryption_key or "default-encryption-key-change-in-production"
    return HybridLLMService(db, key)


def _parse_ideas_from_content(content: str, niche: str, subniche: str, max_count: int) -> List[Dict[str, Any]]:
    """Extrai lista de ideias do texto gerado pela LLM (usado por generate_video_ideas e pelo starter)."""
    ideas = []
    lines = content.strip().split('\n')
    current_idea = {}

    def flush_idea():
        if current_idea and current_idea.get('title') and current_idea['title'] not in ('Título atraente', 'Título', 'Title'):
            ideas.append(current_idea.copy())

    for line in lines:
        raw = line
        line = line.strip().strip('*').strip()
        if not line:
            continue
        if re.match(r'^#+\s*\d+\.', raw) or re.match(r'^\d+\.\s+', line) or re.match(r'^\d+\.\s*$', line):
            flush_idea()
            current_idea = {'title': '', 'description': '', 'viral_potential': 50, 'estimated_views': '1K-10K', 'difficulty': 'medium'}
            title_part = re.sub(r'^#+\s*', '', raw).strip()
            title_match = re.match(r'^\d+\.\s*(.+)', title_part)
            if title_match:
                current_idea['title'] = title_match.group(1).strip('*').strip()
            continue
        if re.match(r'^(Título|Title|Titulo)\s*:?\s*', line, re.I):
            flush_idea()
            if not current_idea:
                current_idea = {'title': '', 'description': '', 'viral_potential': 50, 'estimated_views': '1K-10K', 'difficulty': 'medium'}
            t = re.sub(r'^(Título|Title|Titulo)\s*:?\s*', '', line, flags=re.I).strip()
            if t and t not in ('atraente', 'atractivo'):
                current_idea['title'] = t
            continue
        if re.match(r'^(Descrição|Description|Descricao)\s*:?\s*', line, re.I):
            current_idea['description'] = re.sub(r'^(Descrição|Description|Descricao)\s*:?\s*', '', line, flags=re.I).strip()
            continue
        if re.search(r'Potencial viral|Viral potential', line, re.I):
            m = re.search(r'(\d+)\s*%?', line)
            if m:
                current_idea['viral_potential'] = min(100, max(0, int(m.group(1))))
            continue
        if re.search(r'Visualizações|Views|estimad', line, re.I):
            current_idea['estimated_views'] = line.split(':', 1)[-1].strip() if ':' in line else line
            continue
        if re.search(r'Dificuldade|Difficulty|Nivel', line, re.I):
            low = line.lower()
            if 'easy' in low or 'fácil' in low or 'facil' in low:
                current_idea['difficulty'] = 'easy'
            elif 'hard' in low or 'difícil' in low or 'dificil' in low:
                current_idea['difficulty'] = 'hard'
            else:
                current_idea['difficulty'] = 'medium'
            continue
        if current_idea:
            if not current_idea.get('title') and len(line) > 2:
                current_idea['title'] = line[:500]
            elif current_idea.get('description'):
                current_idea['description'] += ' ' + line
            elif current_idea.get('title'):
                current_idea['description'] = line
    flush_idea()
    if not ideas:
        ideas = [{
            'title': f'Ideia sobre {subniche}',
            'description': content[:200],
            'viral_potential': 70,
            'estimated_views': '10K-50K',
            'difficulty': 'medium'
        }]
    for idea in ideas:
        if idea.get("title"):
            idea["title"] = _sanitize_text(idea["title"])
        if idea.get("description"):
            idea["description"] = _sanitize_text(idea["description"])
    return ideas[:max_count]


def generate_video_ideas_impl(
    db: Session,
    user_id: str,
    niche: str,
    subniche: str,
    count: int = 3,
    content_type: str = "video",
    language: str = "pt-br",
    provider: Optional[str] = None,
    model: Optional[str] = None,
    day_number: Optional[int] = None,
    existing_titles: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Gera ideias de vídeo via LLM. Usado pelo endpoint /generate-ideas e pelo starter (Meu Lançamento).
    Retorna {"ideas": [...], "metadata": {...}}.
    existing_titles: títulos já usados em outros dias para evitar repetição.
    """
    llm_service = get_llm_service(db)
    language_map = {
        "pt-br": "português do Brasil",
        "pt-pt": "português de Portugal",
        "en": "english",
        "es": "español"
    }
    content_language = language_map.get(language or "pt-br", "português do Brasil")
    if language and language.startswith("pt"):
        language_instruction = f"IMPORTANTE: Gere todo o conteúdo em {content_language}. Use termos e expressões naturais do idioma."
    elif language == "es":
        language_instruction = f"IMPORTANTE: Gere todo el contenido en {content_language}. Use términos y expresiones naturales del idioma."
    else:
        language_instruction = f"IMPORTANT: Generate all content in {content_language}. Use natural language terms and expressions."
    day_context = ""
    if day_number is not None and 9 <= day_number <= 18:
        day_context = f"\nEste bloco é para o Dia {day_number - 8} de 10 da sequência de vídeos."
    avoid_context = ""
    if existing_titles:
        avoid_context = "\nNÃO repita temas ou títulos já usados nestes dias anteriores:\n" + "\n".join(f"- {t}" for t in existing_titles[:30])
    prompt = f"""
    {language_instruction}

    Gere {count} ideias virais para {content_type} sobre {subniche} no nicho de {niche}.{day_context}{avoid_context}

    Regras importantes:
    - Cada ideia deve ser ÚNICA e DIFERENTE das outras (ângulos, temas ou formatos distintos).
    - Evite repetir o mesmo tipo de título ou abordagem.

    Para cada ideia, inclua:
    1. Título atraente
    2. Descrição detalhada do conteúdo
    3. Potencial viral (1-100)
    4. Visualizações estimadas
    5. Nível de dificuldade (easy/medium/hard)

    Formate como uma lista numerada com cada seção claramente marcada. Use apenas texto puro (sem HTML como <br>, sem **).
    """
    result = llm_service.generate_content(
        user_id=user_id,
        prompt=prompt,
        request_type="idea_generation",
        max_tokens=1500,
        temperature=0.9,
        provider=provider,
        model=model,
    )
    content = result["content"]
    ideas = _parse_ideas_from_content(content, niche, subniche, count)
    return {
        "ideas": ideas,
        "metadata": {
            "niche": niche,
            "subniche": subniche,
            "content_type": content_type,
            "count_requested": count,
            "language": language or "pt-br",
            "provider": result["provider"],
            "model": result["model"],
            "tokens_used": result["tokens_used"],
            "cost_usd": result["cost_usd"]
        }
    }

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
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Gera script para vídeo usando LLM do usuário.
    """
    try:
        llm_service = get_llm_service(db)
        
        # Determinar idioma para o prompt
        language_map = {
            "pt-br": "português do Brasil",
            "pt-pt": "português de Portugal", 
            "en": "english",
            "es": "español"
        }
        content_language = language_map.get(request_data.language or "pt-br", "português do Brasil")
        
        # Instrução de idioma baseada no selecionado
        if request_data.language and request_data.language.startswith("pt"):
            language_instruction = f"""
            IMPORTANTE: Gere todo o conteúdo em {content_language}. 
            Use termos e expressões naturais do idioma.
            """
        elif request_data.language == "es":
            language_instruction = f"""
            IMPORTANTE: Gere todo el contenido en {content_language}.
            Use términos y expresiones naturales del idioma.
            """
        else:
            language_instruction = f"""
            IMPORTANT: Generate all content in {content_language}.
            Use natural language terms and expressions.
            """
        
        prompt = f"""
        {language_instruction}
        
        Gere um script para vídeo do YouTube de {request_data.duration_minutes} minutos sobre {request_data.subniche} no nicho de {request_data.niche}.
        Estilo: {request_data.style or 'educational'}
        """
        if request_data.topic or request_data.idea_description:
            prompt += f"""
        Baseie o conteúdo nesta ideia:
        Título/tema: {request_data.topic or 'Não especificado'}
        Descrição: {request_data.idea_description or 'Não especificada'}
        """
        prompt += """
        
        Por favor, inclua:
        1. Hook (primeiros 30 segundos)
        2. Estrutura do conteúdo principal
        3. Pontos-chave a abordar
        4. Call to action
        5. Ideias de títulos sugeridos
        
        Formate o script claramente com timestamps e notas do apresentador.
        Se possível, use o formato: HOOK: ... ROTEIRO: ... para separar gancho e conteúdo principal.
        """
        
        result = llm_service.generate_content(
            user_id=str(current_user.id),
            prompt=prompt,
            request_type="script_generation",
            max_tokens=request_data.max_tokens or 2000,
            temperature=request_data.temperature or 0.7
        )
        
        return {
            "script": result["content"],
            "metadata": {
                "niche": request_data.niche,
                "subniche": request_data.subniche,
                "duration_minutes": request_data.duration_minutes,
                "style": request_data.style or "educational",
                "language": request_data.language or "pt-br",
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


@router.post("/generate-titles", response_model=Dict[str, Any])
def generate_video_titles(
    request_data: TitleGenerationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Gera títulos para vídeo usando LLM do usuário.
    """
    try:
        llm_service = get_llm_service(db)
        
        # Determinar idioma para o prompt
        language_map = {
            "pt-br": "português do Brasil",
            "pt-pt": "português de Portugal", 
            "en": "english",
            "es": "español"
        }
        content_language = language_map.get(request_data.language or "pt-br", "português do Brasil")
        
        # Instrução de idioma baseada no selecionado
        if request_data.language and request_data.language.startswith("pt"):
            language_instruction = f"""
            IMPORTANTE: Gere todo o conteúdo em {content_language}. 
            Use termos e expressões naturais do idioma.
            """
        elif request_data.language == "es":
            language_instruction = f"""
            IMPORTANTE: Gere todo el contenido en {content_language}.
            Use términos y expresiones naturales del idioma.
            """
        else:
            language_instruction = f"""
            IMPORTANT: Generate all content in {content_language}.
            Use natural language terms and expressions.
            """
        
        niche_context = f"{request_data.niche}" + (f" / {request_data.subniche}" if request_data.subniche else "")
        prompt = f"""
        {language_instruction}
        
        Gere {request_data.count or 5} títulos atraentes para vídeo do YouTube sobre "{request_data.topic}" no nicho de {niche_context}.
        
        Siga estas melhores práticas:
        1. Mantenha títulos com menos de 60 caracteres quando possível
        2. Use números e gatilhos emocionais
        3. Inclua palavras-chave relevantes
        4. Crie curiosidade
        5. Seja específico e orientado a valor
        
        Formate como uma lista numerada.
        """
        
        result = llm_service.generate_content(
            user_id=str(current_user.id),
            prompt=prompt,
            request_type="title_generation",
            max_tokens=request_data.max_tokens or 1000,
            temperature=request_data.temperature or 0.8
        )
        
        # Processar o conteúdo para extrair títulos
        content = result["content"]
        titles = []
        
        # Tentar extrair lista numerada
        lines = content.strip().split('\n')
        for line in lines:
            line = line.strip()
            # Remover números no início e caracteres especiais
            clean_title = re.sub(r'^\d+\.\s*', '', line)
            clean_title = re.sub(r'^\*\s*', '', clean_title)
            clean_title = re.sub(r'^\-\s*', '', clean_title).strip()
            if clean_title and len(clean_title) > 3:
                titles.append(clean_title)
        
        # Se não encontrou títulos formatados, usar o conteúdo inteiro
        if not titles:
            titles = [content.strip()]
        
        return {
            "titles": titles[:request_data.count or 5],
            "metadata": {
                "topic": request_data.topic,
                "niche": request_data.niche,
                "count_requested": request_data.count or 5,
                "language": request_data.language or "pt-br",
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


@router.post("/generate-ideas", response_model=Dict[str, Any])
def generate_video_ideas(
    request_data: IdeaGenerationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Gera ideias para vídeo usando LLM do usuário.
    """
    try:
        result = generate_video_ideas_impl(
            db=db,
            user_id=str(current_user.id),
            niche=request_data.niche,
            subniche=request_data.subniche,
            count=request_data.count or 5,
            content_type=request_data.content_type,
            language=request_data.language or "pt-br",
            provider=request_data.provider,
            model=request_data.model,
        )
        result["ideas"] = result["ideas"][: request_data.count or 5]
        return result
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error generating ideas: {str(e)}"
        )


def generate_script_impl(
    db: Session,
    user_id: str,
    niche: str,
    subniche: str,
    topic: Optional[str] = None,
    idea_description: Optional[str] = None,
    duration_minutes: int = 10,
    style: str = "educational",
    language: str = "pt-br",
    provider: Optional[str] = None,
    model: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Gera um script de vídeo via LLM. Usado pelo endpoint /generate-script e pelo starter (Meu Lançamento).
    Retorna {"script": str, "metadata": {...}}. O texto pode conter "HOOK: ... ROTEIRO: ..." para parsing.
    """
    llm_service = get_llm_service(db)
    language_map = {
        "pt-br": "português do Brasil",
        "pt-pt": "português de Portugal",
        "en": "english",
        "es": "español"
    }
    content_language = language_map.get(language or "pt-br", "português do Brasil")
    if language and language.startswith("pt"):
        language_instruction = f"IMPORTANTE: Gere todo o conteúdo em {content_language}. Use termos e expressões naturais do idioma."
    elif language == "es":
        language_instruction = f"IMPORTANTE: Gere todo el contenido en {content_language}. Use términos y expresiones naturales del idioma."
    else:
        language_instruction = f"IMPORTANT: Generate all content in {content_language}. Use natural language terms and expressions."
    prompt = f"""
    {language_instruction}

    Gere um script para vídeo do YouTube de {duration_minutes} minutos sobre {subniche} no nicho de {niche}.
    Estilo: {style}
    """
    if topic or idea_description:
        prompt += f"""
    Baseie o conteúdo nesta ideia:
    Título/tema: {topic or 'Não especificado'}
    Descrição: {idea_description or 'Não especificada'}
    """
    prompt += """

    Por favor, inclua:
    1. Hook (primeiros 30 segundos)
    2. Estrutura do conteúdo principal
    3. Pontos-chave a abordar
    4. Call to action

    Formate o script com o formato exato: HOOK: (texto do gancho) ROTEIRO: (conteúdo principal)
    Use apenas texto puro: sem HTML (ex.: sem <br>), sem markdown (ex.: sem ** em volta de palavras).
    """
    result = llm_service.generate_content(
        user_id=user_id,
        prompt=prompt,
        request_type="script_generation",
        max_tokens=2000,
        temperature=0.7,
        provider=provider,
        model=model,
    )
    return {
        "script": result["content"],
        "metadata": {
            "niche": niche,
            "subniche": subniche,
            "provider": result["provider"],
            "model": result["model"],
            "tokens_used": result["tokens_used"],
            "cost_usd": result["cost_usd"]
        }
    }


def _parse_hook_and_script(raw_script: str) -> tuple:
    """Extrai hook e roteiro do texto (formato HOOK: ... ROTEIRO: ... ou fallback). Sanitiza HTML/markdown."""
    raw = (raw_script or "").strip()
    hook = ""
    script = raw
    if "ROTEIRO:" in raw.upper():
        parts = re.split(r"\s*ROTEIRO\s*:\s*", raw, maxsplit=1, flags=re.I)
        if len(parts) >= 2:
            hook_part = parts[0].strip()
            if "HOOK:" in hook_part.upper():
                hook = re.sub(r"^.*?HOOK\s*:\s*", "", hook_part, flags=re.I).strip()
            else:
                hook = hook_part
            script = parts[1].strip()
    elif "HOOK:" in raw.upper():
        parts = re.split(r"\s*HOOK\s*:\s*", raw, maxsplit=1, flags=re.I)
        if len(parts) >= 2:
            hook = parts[1].strip()
            script = raw
        else:
            script = raw
    if not hook and raw:
        first_para = raw.split("\n\n")[0] if "\n\n" in raw else raw.split("\n")[0]
        hook = first_para[:300].strip() if len(first_para) > 300 else first_para
        script = raw
    return _sanitize_text(hook or script[:200]), _sanitize_text(script)
