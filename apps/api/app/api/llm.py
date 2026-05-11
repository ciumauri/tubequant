"""API endpoints para gerenciamento de LLMs com BYOK."""
import json
import math
import re
import unicodedata
import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Literal, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.api.dependencies import get_current_user
from app.api.rate_limit import rate_limit_generation
from app.models.user import User, SubscriptionPlan, subscription_allows_platform_script_runpod
from app.models.llm_config import UserLLMConfig
from app.models.thumbnail_history import ThumbnailHistory
from app.services.hybrid_llm_service import (
    AllLLMProvidersFailedError,
    HybridLLMService,
    _coerce_custom_settings_enabled,
)
from app.services.video_runpod_integration_service import (
    platform_script_runpod_api_key_configured,
    resolve_platform_script_runpod_llm_config,
)
from app.services.image_service import (
    apply_text_overlay_safe_zone,
    build_thumbnail_prompt_free,
    generate_thumbnail_image,
    ImageGenerationError,
)
from app.services.cloudflare_image_service import (
    CloudflareWorkerError,
    generate_image_cloudflare_worker,
)
from app.services.platform_settings_service import (
    get_effective_image_provider_cloudflare_enabled,
    get_effective_image_provider_gemini_enabled,
    get_hidden_llm_provider_ids,
)
from app.services.generated_image_storage import (
    data_url_to_bytes,
    get_generated_image_content,
    normalize_scene_image_bytes_for_video,
    save_generated_image,
    storage_available,
    video_frame_pixel_size,
)
from app.services.editing_rhythm import format_jittered_fallback_timestamp
from app.thumbnail.application.thumbnail_auditor_service import ThumbnailAuditorService
from app.thumbnail.application.thumbnail_quality_guard_service import ThumbnailQualityGuardService
from app.thumbnail.application.thumbnail_pivot_service import ThumbnailPivotService
from app.core.config import settings
from app.script_modeling.domain.language import (
    build_script_language_instruction,
    cross_language_modeling_rules,
    normalize_script_language_tag,
    script_language_prompt_family,
    script_output_display_en,
)
from app.core.database import get_db, SessionLocal
from app.models.image_generation_task import ImageGenerationTask
from app.schemas.script_generation import ScriptGenerationResponse

router = APIRouter(prefix="/api/llm")

# ---------------------------------------------------------------------------
# Templates de gancho viral — usados nos prompts de modelagem
# ---------------------------------------------------------------------------
HOOK_TEMPLATES: dict[str, str] = {
    "negativo":          "Pare de [Ação Comum] se não quiser destruir o seu [Resultado].",
    "descoberta":        "Eu testei [X] por [Tempo] e o que eu descobri vai mudar a forma como você vê [Nicho].",
    "contra_intuitivo":  "Todo mundo diz para fazer [A], mas é exatamente por isso que você está falhando. O segredo é [B].",
    "beneficio":         "Neste vídeo, vou mostrar exatamente como saí de [A] para [B] com uma técnica simples.",
    "pergunta":          "Você já se perguntou por que [Resultado Grande] acontece enquanto o seu canal está travado?",
}

VALID_HOOK_STYLES = list(HOOK_TEMPLATES.keys())

# Persona e regras do Motor C: Copywriter de Retenção (The Game)
RETENTION_COPYWRITER_RULES = """
Você é um especialista em roteiros para Canais Dark e Tech de alta retenção. Seu objetivo NÃO é ensinar; é manter o espectador assistindo até o último segundo.

REGRAS DE OURO:
- HOOK (0-15s): PROIBIDO introduções formais ("Olá", "Neste vídeo", "Hoje vou mostrar"). Comece direto na DOR ou no benefício catastrófico. Use Open Loop: prometa algo que só será revelado no final.
- PUNCHLINES: Não use frases motivacionais genéricas. Use Pattern Interrupts (quebras de padrão). Ex: "Se você fizer como todo mundo, seu código vai quebrar na sexta à noite."
- LINGUAGEM: Tom "Conversational & Sharp" — conversa de bar com autoridade técnica.
- ESTRUTURA: (1) Problema Real — onde o desenvolvedor sofre? (2) A Solução (The Bridge) — a ferramenta como seguro contra o caos. (3) Execução — passo a passo rápido, sem encheção de linguiça.
- MENOS "O que é", MAIS "Como faz": Corte definições de dicionário. Vá direto para a dor e a solução.
"""

RETENTION_HARDCORE_EXTRA = """
MODO HARDCORE: Gancho em no máximo 2 frases (soco no estômago em 5 segundos). Substitua punchlines teóricas por "Insider Secrets" (ex: "O que ninguém te conta sobre o custo do New Relic..."). Zero introdução; comece com a catástrofe ou a pergunta que prende.
"""


# Siglas conhecidas que forçamos soletradas (CGI -> C-G-I). Lista extensível.
_SIGLAS_PARA_SOLETRAR = (
    "CGI", "NASA", "NATO", "FBI", "CIA", "CDC", "FDA", "HIV", "DNA", "RNA",
    "USA", "UK", "EU", "UN", "VR", "AR", "AI", "CEO", "API", "URL",
    "PDF", "HTML", "GPS", "USB", "HD", "4K", "UHD", "RPM", "MPH", "KPH",
    "AM", "PM", "AD", "BC", "IQ", "EQ", "VIP", "FAQ", "DIY", "MVP", "IPO",
)
# Palavras comuns que NUNCA devem ser soletradas (EN, PT, ES, FR, IT).
# Regex só casa [A-Z] (ASCII), então palavras com acento (ESTÁ, SÃO) não entram.
_STOPLIST_SOLETRAR = frozenset({
    "I", "A", "O", "E", "U", "THE", "AND", "OR", "SO", "TO", "IN", "ON", "AT", "BY", "OF", "AS", "IS", "IT", "BE", "WE", "HE", "ME", "MY", "NO", "GO", "DO", "UP", "US", "AN", "IF", "OH", "ALL", "FOR", "NOT", "BUT", "HAD", "HAS", "HER", "HIM", "HIS", "OUR", "OUT", "SAY", "SHE", "WHO", "HOW", "NOW", "NEW", "OLD", "SEE", "WAY", "DAY", "MAY", "GET", "GOT", "LET", "PUT", "RUN", "SET", "SIT", "TRY", "USE", "VIA", "JOB", "TOP", "BIG", "END",
    "FIM", "COM", "SEM", "POR", "QUE", "NAO", "MAIS", "MUITO", "ESSE", "ESSA", "OS", "AS", "UM", "UMA", "UMS", "UMAS", "DEL", "DOS", "DAS", "PELO", "PELA", "NOS", "NAS", "ESTE", "ESTA", "ISTO", "AQUELE", "AQUELA", "CADA", "OUTRO", "MESMO", "MESMA", "ENTRE", "SOBRE", "DEPOIS", "ANTES", "QUANDO", "ONDE", "COMO", "ENTAO", "ASSIM", "APENAS", "AINDA", "SEMPRE", "NUNCA", "POUCO", "TUDO", "NADA", "ALGO", "ALGUEM", "AQUI", "ALI", "LA",
    "EU", "SE", "EM", "JA", "MAS", "SIM", "TE", "LE", "OU", "VO", "SU",
    "EL", "LA", "LOS", "LAS", "UN", "UNA", "ES", "EN", "SI", "YA", "AL", "SON", "SUS", "LES", "ESO", "ESA", "ESE",
    "LE", "LES", "UNE", "DES", "EST", "OUI", "NON", "AUX", "DANS", "SES", "CES",
    "IL", "LO", "GLI", "CHE", "SONO", "PER", "CON", "MA", "SU",
})

def get_clean_narration_text(script: str) -> str:
    """
    Hardcore Mode: texto estritamente para narração (ElevenLabs/Play.ht).
    Remove headers de bloco [TEXTO], direções de cena, notas do autor entre parênteses
    e markdown. Ajusta siglas (soletrar ou letra-número) e pontuação para respiro.
    """
    if not script or not isinstance(script, str):
        return ""
    text = script.strip()

    # 1. Remove qualquer texto entre colchetes [TEXTO]
    text = re.sub(r"\[.*?\]", "", text)

    # 2. Remove direções de cena (linhas que começam com Cena:, Visual:, etc.)
    patterns_to_remove = [
        r"(?m)^\s*Cena\s*\d*\s*:.*",
        r"(?m)^\s*Visual\s*:.*",
        r"(?m)^\s*Corte\s+para\s*:.*",
        r"(?m)^\s*Imagem\s+de\s*:.*",
        r"(?m)^\s*HOOK\s*:.*",
        r"(?m)^\s*ROTEIRO\s*:.*",
    ]
    for pattern in patterns_to_remove:
        text = re.sub(pattern, "", text, flags=re.I)

    # 3. Remove instruções entre parênteses (pausa dramática, tom de voz, etc.)
    text = re.sub(r"\(.*?\)", "", text)

    # 4. Remove markdown (asteriscos, underscores, hashtags)
    text = text.replace("**", "").replace("__", "")
    text = re.sub(r"#+\s*", "", text)

    # 5. Limpeza de espaços e quebras: uma linha por frase, junta com espaço
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    clean_text = " ".join(lines)
    clean_text = re.sub(r"\s+", " ", clean_text)

    # 6. Siglas: soletrar para o TTS não ler como palavra (CGI -> C-G-I, etc.)
    for sigla in _SIGLAS_PARA_SOLETRAR:
        pattern = r"\b" + re.escape(sigla) + r"\b"
        soletrado = "-".join(sigla)  # CGI -> C-G-I
        clean_text = re.sub(pattern, soletrado, clean_text, flags=re.I)

    # 6b. Genérico: qualquer palavra só em MAIÚSCULAS (2–6 letras) que não seja palavra comum
    def _soletrar_se_sigla(m: re.Match) -> str:
        word = m.group(0)
        if word.upper() in _STOPLIST_SOLETRAR:
            return word
        return "-".join(word)  # OBS -> O-B-S
    clean_text = re.sub(r"\b[A-Z]{2,6}\b", _soletrar_se_sigla, clean_text)

    # 7. Códigos letra-número (B-25, P-51, F-16): hyphen -> espaço para não ler "menos"
    clean_text = re.sub(r"\b([A-Za-z]+)-(\d+)\b", r"\1 \2", clean_text)

    # 8. Ponto e vírgula -> reticências para pausa dramática (documentário)
    clean_text = clean_text.replace(";", " ... ")

    clean_text = re.sub(r"\s+", " ", clean_text).strip()
    # 9. Sem espaço antes do ponto final (tom "continua" no ElevenLabs)
    clean_text = re.sub(r"\s+\.\s*$", ".", clean_text)
    return clean_text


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
    provider: str = Field(
        ...,
        description="Provider name (openai, gemini, groq, anthropic). RunPod não é BYOK.",
    )
    api_key: str = Field(..., description="API key for the provider")
    model: str = Field(..., description="Model name")
    custom_settings: Optional[Dict[str, Any]] = None
    config_name: Optional[str] = Field(
        None,
        max_length=100,
        description="Nome para identificar esta chave (ex.: várias contas do mesmo provedor).",
    )


class LLMTestConnectionRequest(BaseModel):
    """POST /test-connection — não persiste. `config_id` restringe o teste a uma linha BYOK salva."""

    provider: str
    model: str
    api_key: Optional[str] = Field(
        None,
        description="Opcional se config_id for enviado (usa a chave descriptografada da BD).",
    )
    config_id: Optional[str] = Field(
        None,
        description="UUID da config em /configs — testa só essa chave (várias gemini-2.5-flash).",
    )
    custom_settings: Optional[Dict[str, Any]] = None
    config_name: Optional[str] = None


class LLMConfigUpdate(BaseModel):
    """PATCH parcial: só campos enviados são atualizados."""

    provider: Optional[str] = Field(None, description="Provider name (openai, gemini, groq, anthropic)")
    model: Optional[str] = Field(None, description="Model name")
    api_key: Optional[str] = Field(None, description="Nova chave; omitir ou vazio mantém a atual")
    config_name: Optional[str] = Field(
        None,
        max_length=100,
        description="Nome amigável; string vazia remove o nome.",
    )
    custom_settings: Optional[Dict[str, Any]] = None


class LLMConfigResponse(BaseModel):
    id: str
    provider: str
    display_name: str
    model: str
    available_models: List[str]
    custom_settings: Optional[Dict[str, Any]]
    config_name: Optional[str] = None
    sort_order: int = Field(
        0,
        description="Ordem de tentativa nas chamadas BYOK (0 = primeiro). Atualize com PUT /configs/order.",
    )
    last_used_at: Optional[datetime]
    created_at: datetime
    is_enabled: bool = True
    is_primary: bool = False


class LLMConfigWithKeyResponse(LLMConfigResponse):
    api_key: str


def _user_llm_to_response(config: UserLLMConfig, llm_service: HybridLLMService) -> LLMConfigResponse:
    providers = llm_service.get_available_providers()
    provider_info = next((p for p in providers if p["name"] == config.provider_id), {})
    settings = config.custom_settings or {}
    return LLMConfigResponse(
        id=str(config.id),
        provider=config.provider_id,
        display_name=provider_info.get("display_name", config.provider_id),
        config_name=getattr(config, "config_name", None),
        model=config.model_name,
        available_models=[m["name"] for m in provider_info.get("models", [])],
        custom_settings={k: v for k, v in settings.items() if not str(k).startswith("_")},
        last_used_at=config.last_used_at,
        created_at=config.created_at,
        is_enabled=_coerce_custom_settings_enabled(settings.get("_enabled", True)),
        is_primary=bool(settings.get("_primary", False)),
        sort_order=int(getattr(config, "sort_order", 0) or 0),
    )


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
    language: Optional[str] = Field(default="pt-BR", description="Content language (BCP-47, catálogo da plataforma)")
    topic: Optional[str] = Field(None, description="Video topic / idea title (for script based on an idea)")
    idea_description: Optional[str] = Field(None, description="Idea description (for script based on an idea)")
    target_audience: Optional[str] = Field(None, description="Target audience")
    key_points: Optional[List[str]] = Field(None, description="Key points to include")
    llm_config_id: Optional[str] = Field(
        None,
        description="UUID de uma config BYOK: tentar primeiro nesta geração (ignorado se use_platform_runpod).",
    )
    use_platform_runpod: bool = Field(
        False,
        description="Usar refinaria RunPod da plataforma (Pro/Enterprise + chave no Admin).",
    )
    provider: Optional[str] = Field(None, description="LLM provider")
    model: Optional[str] = Field(None, description="LLM model")
    max_tokens: Optional[int] = Field(default=2000, description="Max tokens")
    temperature: Optional[float] = Field(default=0.7, description="Temperature")
    max_words: Optional[int] = Field(None, ge=50, le=2000, description="Maximum word limit for the script")
    # Modelagem de sucesso
    reference_video_title: Optional[str] = Field(None, description="Título do vídeo Outlier usado como molde estrutural")
    reference_video_id: Optional[str] = Field(None, max_length=16, description="ID do vídeo Outlier de referência")
    hook_style: Optional[str] = Field(None, description="Estilo de gancho viral: negativo|descoberta|contra_intuitivo|beneficio|pergunta")
    retention_level: Optional[str] = Field("default", description="default = Copywriter de Retenção; hardcore = gancho ultra-curto, zero enrolação")
    expert_pipeline_state: Optional[Dict[str, Any]] = Field(
        None,
        description="Legado: ignorado (geração atual usa uma chamada LLM).",
    )
    strict_retention: bool = Field(
        False,
        description=(
            "Reservado: quando o pipeline enviar beats PicoClaw no mesmo pedido, "
            "`True` obrigará roteiro a passar na validação de retenção (422 se falhar)."
        ),
    )


class TitleGenerationRequest(BaseModel):
    topic: str = Field(..., description="Video topic")
    niche: str = Field(..., description="Niche category")
    subniche: Optional[str] = Field(None, description="Specific subniche (optional)")
    target_audience: Optional[str] = Field(None, description="Target audience")
    keywords: Optional[List[str]] = Field(None, description="Keywords to include")
    count: Optional[int] = Field(default=5, ge=1, le=10, description="Number of titles")
    language: Optional[str] = Field(default="pt-BR", description="Content language (BCP-47, catálogo da plataforma)")
    provider: Optional[str] = Field(None, description="LLM provider")
    model: Optional[str] = Field(None, description="LLM model")
    max_tokens: Optional[int] = Field(default=1000, description="Max tokens")
    temperature: Optional[float] = Field(default=0.8, description="Temperature")
    # Modelagem de sucesso
    reference_video_title: Optional[str] = Field(None, description="Título do vídeo Outlier para modelagem do gatilho mental")
    hook_style: Optional[str] = Field(None, description="Estilo de gancho viral")


class CTRAdvisorRequest(BaseModel):
    title: str = Field(..., min_length=3, max_length=200, description="Título do vídeo a analisar")
    niche: str = Field(..., description="Nicho do canal")
    subniche: Optional[str] = Field(None, description="Sub-nicho")
    hook_style: Optional[str] = Field(None, description="Estilo de gancho escolhido")
    reference_video_title: Optional[str] = Field(None, description="Título do vídeo de referência")
    provider: Optional[str] = Field(None)
    model: Optional[str] = Field(None)


class CTRAdvisorResponse(BaseModel):
    score: int = Field(..., ge=0, le=100, description="Nota geral de potencial viral (0-100)")
    clarity: int = Field(..., ge=0, le=10, description="Clareza: o espectador entende o que vai ganhar?")
    curiosity: int = Field(..., ge=0, le=10, description="Curiosidade: o título esconde a entrega principal?")
    emotion: int = Field(..., ge=0, le=10, description="Emoção: uso de palavras de poder")
    improved_title: str = Field(..., description="Versão melhorada do título")
    thumbnail_concept: str = Field(..., description="Elemento visual central sugerido para a thumbnail")
    thumbnail_text: str = Field(..., description="Frase curta padrão (3-4 palavras) para overlay")
    short_thumb_options: List[str] = Field(
        default_factory=list,
        description="3 opções de gatilho de curiosidade (3-4 palavras cada), ex: VOCÊ NÃO SABIA!, O SEGREDO",
    )
    feedback: str = Field(..., description="Explicação dos pontos fortes e fracos")


# Motor F: Scene Visualizer — guia de cenas (1 chamada LLM → JSON, alinhado à main)
class VisualSceneItem(BaseModel):
    timestamp_estimated: str = Field(..., description="Ex.: 0:00-0:15 ou 00:30-00:45")
    audio_segment: str = Field(..., description="Resumo do que a voz diz nesse trecho")
    scene_prompt_en: str = Field(..., description="Prompt em inglês para Midjourney/DALL-E (cena a exibir)")
    stock_video_query: str = Field(
        default="",
        description=(
            "Frase CURTA em inglês só para busca em stock (Pexels/Pixabay):4–12 palavras, "
            "assunto concreto. NÃO copiar scene_prompt_en; sem '8k', 'cinematic lighting', "
            "photorealistic — pense na caixa de pesquisa do site de stock."
        ),
    )
    scene_description_pt: str = Field(
        default="",
        description="Opcional; não preenchido neste modo (compat UI).",
    )
    video_prompt_en: str = Field(
        default="",
        description=(
            "English prompt for text-to-video AI (Runway, Pika, Kling, etc.): motion, camera move, "
            "subject over time. NOT a still frame; do not copy scene_prompt_en verbatim."
        ),
    )


class VisualScriptRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    script: str = Field(..., min_length=50, description="Roteiro completo (áudio) para gerar o guia visual")
    narration_duration_sec: Optional[float] = Field(
        None,
        ge=3,
        le=7200,
        description=(
            "Duração real da narração em segundos (ex.: metadata do MP3). "
            "Quando enviado, os timestamp_estimated são reescalados linearmente para cobrir 0 até este valor."
        ),
    )


class VisualScriptResponse(BaseModel):
    scenes: List[VisualSceneItem] = Field(..., description="Lista de cenas com timestamp, áudio e prompt visual")


class ExportProductionGuideRequest(BaseModel):
    """Body para gerar o PDF do Guia Viral de Produção (dados do SyncEngine + thumbnail)."""
    script: str = Field(..., min_length=1, description="Roteiro limpo para cálculo de tempo")
    scenes: List[VisualSceneItem] = Field(..., description="Cenas com scene_prompt_en (B-Roll)")
    thumbnail_concept: Optional[str] = Field("", description="Conceito/prompt da thumbnail para a seção final")
    thumbnail_text: Optional[str] = Field("", description="Texto de impacto (overlay) da capa")
    dark_mode: Optional[bool] = Field(False, description="True = tema escuro (tela); False = P&B minimalista para impressão")


# Motor E: apenas Gemini Pro e TubeQuant AI (Cloudflare Worker)
THUMBNAIL_PRO_PLANS = (SubscriptionPlan.CREATOR.value, SubscriptionPlan.PRO.value, SubscriptionPlan.ENTERPRISE.value)
THUMBNAIL_QUOTA_PRO_PER_DAY = 100      # Gemini Pro (Nano Banana 2)


class ThumbnailGenerateRequest(BaseModel):
    title: str = Field(..., min_length=1, description="Título do vídeo (reference_video_title ou topic)")
    niche: Optional[str] = Field(None, description="Nicho do projeto")
    subniche: Optional[str] = Field(None, description="Sub-nicho do projeto")
    script: Optional[str] = Field(None, description="Roteiro do vídeo para extrair elemento visual central (gera thumb única por conteúdo)")
    thumbnail_text_hint: Optional[str] = Field(None, description="Frase curta do CTR Advisor (3-4 palavras); nunca o título completo")
    model_tier: Optional[str] = Field(
        "pro",
        description="'pro' = Gemini Pro | 'cloudflare' = TubeQuant AI | 'meta_ai' = Meta.ai via fila Celery (só assíncrono)",
    )
    model: Optional[str] = Field(None, description="ID do modelo Workers AI quando model_tier=cloudflare (ex.: @cf/black-forest-labs/flux-1-schnell)")
    aspect_ratio: Optional[str] = Field("16:9", description="Proporção da imagem: 16:9 (vídeo), 9:16 (Shorts), 1:1. Default 16:9.")
    project_id: Optional[str] = Field(None, description="ID do projeto/sessão para histórico (ex: content_plan_id)")
    force_python_overlay: Optional[bool] = Field(False, description="Se True, gera imagem sem texto e carimba o texto via PIL (Safe Zone)")
    concept_only: Optional[bool] = Field(False, description="Se True, só gera o conceito/prompt (sem consumir quota de imagem)")
    thumbnail_concept_used: Optional[str] = Field(None, description="Conceito já gerado; enviar ao gerar a imagem para não reextrair")


class ThumbnailGenerateResponse(BaseModel):
    image_url: Optional[str] = Field(None, description="Data URL ou URL da imagem (preview)")
    download_url: Optional[str] = Field(None, description="Path para download (GET /api/llm/generated-image/{id}); só se storage ativo")
    prompt_used: str = Field(..., description="Prompt em inglês enviado ao gerador")
    thumbnail_text: Optional[str] = Field(None, description="3 palavras em maiúsculas para overlay")
    thumbnail_concept_used: Optional[str] = Field(None, description="Conceito visual central usado (extraído do roteiro/título); exibir no Kit do vídeo")
    model_used: str = Field("Gemini Pro", description="Modelo usado: Gemini Pro | TubeQuant AI")
    tier_at_generation: str = Field("pro", description="pro | cloudflare | meta_ai")
    quota_remaining: Optional[int] = Field(None, description="Quota restante no dia para o tier usado")
    thumbnail_audit: Optional[Dict[str, Any]] = Field(None, description="Thumbnail Auto-Score (Groq Vision): technical_score, readability, contrast_issue, critique, fix_suggestion")


class ThumbnailPivotRequest(BaseModel):
    """Regeneração Estratégica: feedback do usuário para refinar a thumbnail com Groq + Cloudflare + Quality Guard."""
    project_id: Optional[str] = Field(None, description="ID do projeto para salvar no storage/histórico")
    feedback: str = Field(..., min_length=1, max_length=2000, description="O que o usuário quer mudar (ex: mais sombrio, menos texto)")
    overlay_text: Optional[str] = Field("WATCH NOW", description="Texto do overlay na nova thumb")
    current_image_url: Optional[str] = Field(None, description="URL da thumbnail atual (ex: /api/llm/generated-image/{id}) para a Groq analisar")
    niche: Optional[str] = Field(None, description="Nicho do vídeo")
    archetype: Optional[str] = Field("", description="Arquétipo da thumb (ex: curiosity, shock)")


class GenerateImageRequest(BaseModel):
    """Geração de imagem via Cloudflare Image Worker (Workers AI). Requer CLOUDFLARE_IMAGE_WORKER_* no .env."""
    prompt: str = Field(..., min_length=1, max_length=2000, description="Prompt em texto para gerar a imagem")
    model: Optional[str] = Field(None, description="ID do modelo Workers AI (ex.: @cf/black-forest-labs/flux-1-schnell). Se vazio, o worker usa o padrão.")
    aspect_ratio: Optional[str] = Field("16:9", description="Proporção da imagem: 16:9 (vídeo), 9:16 (Shorts), 1:1. Default 16:9.")
    project_id: Optional[str] = Field(None, description="ID do projeto/vídeo para organizar no storage (ex: kit_viral_launchId_d1_v0)")
    video_resolution: Literal["full-hd", "hd", "sd"] = Field(
        "full-hd",
        description="Resolução do grupo no JSON de vídeo; usada com aspect_ratio para gravar no R2 no tamanho exacto do frame (ex. 1920×1080 ou 1080×1920).",
    )
    normalize_to_video_frame: bool = Field(
        True,
        description="Se True (default), redimensiona os pixels antes do upload para coincidir com o render MoviePy (menos custo no worker).",
    )


class GenerateImageResponse(BaseModel):
    image_url: str = Field(..., description="Data URL da imagem (preview) ou URL de download se storage ativo")
    download_url: Optional[str] = Field(None, description="URL para download (GET /api/llm/generated-image/{id}); só preenchido se storage ativo")


class GenerateThumbnailAsyncResponse(BaseModel):
    """Resposta ao disparar geração assíncrona de thumbnail."""
    task_id: str = Field(..., description="ID da tarefa para consultar status")
    message: str = Field(default="Geração iniciada. Consulte o status pelo task_id.")
    status_url: str = Field(..., description="URL para polling: GET /api/llm/image-task-status/{task_id}")


class ImageTaskStatusResponse(BaseModel):
    """Status da tarefa de geração de imagem (thumbnail ou image)."""
    task_id: str = Field(..., description="ID da tarefa")
    task_type: str = Field(..., description="thumbnail | image")
    status: str = Field(..., description="pending | processing | completed | failed")
    progress: int = Field(..., ge=0, le=100, description="Percentual 0–100")
    current_step: Optional[str] = Field(None, description="Mensagem do passo atual")
    result_image_url: Optional[str] = Field(None, description="URL da imagem ao concluir")
    result_download_url: Optional[str] = Field(None, description="URL de download ao concluir")
    result_metadata: Optional[Dict[str, Any]] = Field(None, description="prompt_used, thumbnail_text, model_used, etc.")
    error_message: Optional[str] = Field(None, description="Mensagem de erro se status=failed")


class GenerateImageAsyncResponse(BaseModel):
    """Resposta ao disparar geração assíncrona de imagem (cena)."""
    task_id: str = Field(..., description="ID da tarefa para consultar status")
    message: str = Field(default="Geração iniciada. Consulte o status pelo task_id.")
    status_url: str = Field(..., description="URL para polling: GET /api/llm/image-task-status/{task_id}")


class ExtractThumbnailTextRequest(BaseModel):
    script: str = Field(..., min_length=100, description="Roteiro completo para extrair o texto de overlay")
    more_urgency: bool = Field(default=False, description="Regenerar com mais urgência e menos formalidade (botão Regenerar)")
    language: Optional[str] = Field(default=None, description="Idioma do roteiro (en, pt-BR, etc.). Se informado, overlay e options saem no mesmo idioma.")


class ExtractThumbnailTextResponse(BaseModel):
    thumb_overlay_text: str = Field(..., description="3 palavras mais impactantes em MAIÚSCULAS (ex: CHEGA DE BUGS)")
    why: Optional[str] = Field(None, description="Por que esse texto funciona com o roteiro")
    options: Optional[List[str]] = Field(None, description="3 opções: ângulo Medo, Ganho, Curiosidade (3 palavras cada)")


class CTRPredictRequest(BaseModel):
    image_url: Optional[str] = Field(None, min_length=10, description="Data URL ou URL da thumbnail para análise")
    image_id: Optional[str] = Field(None, description="ID da imagem no storage (ex: 123_thumb_xxx.jpg); usa quando só download_url está disponível")
    video_title: str = Field(..., min_length=1, max_length=500, description="Título do vídeo")


class CTRPredictResponse(BaseModel):
    score: int = Field(..., ge=0, le=100, description="Nota de 0 a 100 (potencial de CTR)")
    status_key: str = Field(..., description="flop_risk | potencial | viral_ready")
    strengths: List[str] = Field(default_factory=list, description="Pontos fortes da thumb + título")
    suggestion: Optional[str] = Field(None, description="Ajuste sugerido (uma frase)")
    tips: List[str] = Field(default_factory=list, description="Dicas de otimização do expert")


class IdeaGenerationRequest(BaseModel):
    niche: str = Field(..., description="Main niche")
    subniche: str = Field(..., description="Specific subniche")
    content_type: str = Field(..., description="Content type (video, series, shorts, etc)")
    target_audience: Optional[str] = Field(None, description="Target audience")
    count: Optional[int] = Field(default=5, ge=1, le=10, description="Number of ideas")
    language: Optional[str] = Field(default="pt-BR", description="Content language (BCP-47, catálogo da plataforma)")
    provider: Optional[str] = Field(None, description="LLM provider")
    model: Optional[str] = Field(None, description="LLM model")
    max_tokens: Optional[int] = Field(default=1500, description="Max tokens")
    temperature: Optional[float] = Field(default=0.9, description="Temperature")


def get_llm_service(db, encryption_key: str = None):
    """Dependency para obter serviço LLM."""
    from app.core.config import settings
    key = encryption_key or settings.encryption_key or "default-encryption-key-change-in-production"
    return HybridLLMService(db, key)


def translate_text_for_user(
    db: Session,
    user_id: str,
    text: str,
    target_lang: str,
) -> str:
    """
    Traduz texto para o idioma alvo usando o LLM do usuário.
    target_lang: 'pt-BR' (português) ou 'en-US' (inglês).
    Retorna o texto traduzido ou o original em caso de falha.
    """
    if not (text or text.strip()):
        return text or ""
    lang_instruction = (
        "português do Brasil (PT-BR)" if (target_lang or "").upper().startswith("PT")
        else "English (US)"
    )
    prompt = (
        f"Translate the following text to {lang_instruction}. "
        "Output ONLY the translation, no quotes, no explanation.\n\n"
        f"{text.strip()}"
    )
    try:
        llm_service = get_llm_service(db)
        result = llm_service.generate_content(
            user_id=user_id,
            prompt=prompt,
            request_type="title_translation",
            max_tokens=300,
            temperature=0.3,
        )
        out = (result.get("content") or "").strip().strip('"')
        return out[:500] if out else text.strip()
    except Exception:
        return text.strip()


def translate_seed_to_viral_us(
    db: Session,
    user_id: str,
    seed: str,
) -> str:
    """
    Traduz a seed do usuário para o termo de busca viral equivalente nos EUA.
    Não é tradução literal: entrega o ângulo de curiosidade/mistério que mais busca no YouTube USA.
    Ex: "Egito" -> "Ancient Egypt secrets revealed" em vez de "Egypt".
    """
    if not (seed or seed.strip()):
        return seed or ""
    prompt = (
        "Convert this topic into the single most viral YouTube search phrase in US English "
        "for curiosity, mystery, or documentary-style content. "
        "Output ONLY the search phrase (2-6 words), no quotes, no explanation.\n\n"
        f"Topic: {seed.strip()}"
    )
    try:
        llm_service = get_llm_service(db)
        result = llm_service.generate_content(
            user_id=user_id,
            prompt=prompt,
            request_type="seed_viral_us",
            max_tokens=80,
            temperature=0.4,
        )
        out = (result.get("content") or "").strip().strip('"\'')
        return out[:200] if out else seed.strip()
    except Exception:
        return seed.strip()


_IDEA_LABEL_PREFIXES = re.compile(
    r'^(título\s*atraente|título|title|titulo|titulo atraente)\s*:?\s*',
    re.I,
)
_SKIP_TITLES = frozenset(['título atraente', 'titulo atraente', 'título', 'titulo', 'title', ''])


def _clean_idea_title(raw: str) -> str:
    """Remove prefixos como 'TITULO:', '**Título atraente:**', '1.' de um título."""
    s = raw.strip().strip('*').strip()
    # Remove marcadores de markdown "**Label:**"
    s = re.sub(r'^\*{0,2}[^:]{0,40}:\*{0,2}\s*', '', s).strip()
    # Remove numeração "1." ou "1)"
    s = re.sub(r'^\d+[.)]\s*', '', s).strip('*').strip()
    return s


def _parse_ideas_from_content(content: str, niche: str, subniche: str, max_count: int) -> List[Dict[str, Any]]:
    """
    Extrai lista de ideias do texto gerado pela LLM.
    Suporta dois formatos:
      Formato A (novo — sem ambiguidade):
        IDEIA N:
        TITULO: ...
        DESCRICAO: ...
        VIRAL: ...
        VIEWS: ...
        DIFICULDADE: ...
      Formato B (legado — lista numerada com sub-itens):
        1. Título do vídeo
           Descrição: ...
    """
    ideas: List[Dict[str, Any]] = []
    lines = content.strip().split('\n')
    current_idea: Dict[str, Any] = {}

    def _new_idea() -> Dict[str, Any]:
        return {'title': '', 'description': '', 'viral_potential': 50, 'estimated_views': '1K-10K', 'difficulty': 'medium'}

    def flush_idea():
        title = (current_idea.get('title') or '').strip()
        if current_idea and title and title.lower() not in _SKIP_TITLES and len(title) > 3:
            ideas.append(current_idea.copy())

    for raw_line in lines:
        line = raw_line.strip()
        clean = line.strip('*').strip()

        if not clean:
            continue

        # ── Formato A: início de bloco "IDEIA N:" ──────────────────────────
        if re.match(r'^IDEIA\s+\d+\s*:', clean, re.I):
            flush_idea()
            current_idea = _new_idea()
            continue

        # ── Formato A: campos TITULO / DESCRICAO / VIRAL / VIEWS / DIFICULDADE ─
        if re.match(r'^TITULO\s*:', clean, re.I):
            val = re.sub(r'^TITULO\s*:\s*', '', clean, flags=re.I).strip('*').strip()
            if val:
                current_idea['title'] = val
            continue
        if re.match(r'^DESCRICAO\s*:', clean, re.I):
            val = re.sub(r'^DESCRICAO\s*:\s*', '', clean, flags=re.I).strip()
            current_idea['description'] = val
            continue
        if re.match(r'^VIRAL\s*:', clean, re.I):
            m = re.search(r'(\d+)', clean)
            if m:
                current_idea['viral_potential'] = min(100, max(0, int(m.group(1))))
            continue
        if re.match(r'^VIEWS\s*:', clean, re.I):
            current_idea['estimated_views'] = re.sub(r'^VIEWS\s*:\s*', '', clean, flags=re.I).strip()
            continue
        if re.match(r'^DIFICULDADE\s*:', clean, re.I):
            low = clean.lower()
            if 'easy' in low or 'fácil' in low or 'facil' in low:
                current_idea['difficulty'] = 'easy'
            elif 'hard' in low or 'difícil' in low or 'dificil' in low:
                current_idea['difficulty'] = 'hard'
            else:
                current_idea['difficulty'] = 'medium'
            continue

        # ── Formato B legado: "1. Título" ou "## 1. Título" ────────────────
        if re.match(r'^#+\s*\d+\.', raw_line) or re.match(r'^\d+\.\s+', clean) or re.match(r'^\d+\.\s*$', clean):
            flush_idea()
            current_idea = _new_idea()
            title_raw = re.sub(r'^#+\s*', '', raw_line).strip()
            m = re.match(r'^\d+[.)]\s*(.+)', title_raw)
            if m:
                candidate = _clean_idea_title(m.group(1))
                if candidate.lower() not in _SKIP_TITLES:
                    current_idea['title'] = candidate
            continue

        # ── Formato B legado: "Título: ..." ou "**Título atraente:** ..." ───
        if _IDEA_LABEL_PREFIXES.match(clean):
            flush_idea()
            if not current_idea:
                current_idea = _new_idea()
            val = _IDEA_LABEL_PREFIXES.sub('', clean).strip('*').strip()
            if val and val.lower() not in _SKIP_TITLES:
                current_idea['title'] = val
            continue

        # ── Formato B legado: campo Descrição ───────────────────────────────
        if re.match(r'^(Descrição|Description|Descricao)\s*:?\s*', clean, re.I):
            val = re.sub(r'^(Descrição|Description|Descricao)\s*:?\s*', '', clean, flags=re.I).strip()
            current_idea['description'] = val
            continue

        # ── Formato B legado: potencial viral ──────────────────────────────
        if re.search(r'Potencial\s*viral|Viral\s*potential', clean, re.I):
            m = re.search(r'(\d+)', clean)
            if m:
                current_idea['viral_potential'] = min(100, max(0, int(m.group(1))))
            continue

        # ── Formato B legado: views ─────────────────────────────────────────
        if re.search(r'Visuali[zs]ações|Estimated\s*views|Views\s*estimad', clean, re.I):
            current_idea['estimated_views'] = clean.split(':', 1)[-1].strip() if ':' in clean else clean
            continue

        # ── Formato B legado: dificuldade ───────────────────────────────────
        if re.search(r'Dificuldade|Difficulty|N[ií]vel', clean, re.I):
            low = clean.lower()
            if 'easy' in low or 'fácil' in low or 'facil' in low:
                current_idea['difficulty'] = 'easy'
            elif 'hard' in low or 'difícil' in low or 'dificil' in low:
                current_idea['difficulty'] = 'hard'
            else:
                current_idea['difficulty'] = 'medium'
            continue

        # ── Linha genérica — preencher campos em falta ──────────────────────
        if current_idea:
            if not current_idea.get('title') and len(clean) > 4:
                current_idea['title'] = clean[:500]
            elif current_idea.get('title') and not current_idea.get('description') and len(clean) > 10:
                current_idea['description'] = clean
            elif current_idea.get('description'):
                current_idea['description'] += ' ' + clean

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
    language: str = "pt-BR",
    provider: Optional[str] = None,
    model: Optional[str] = None,
    day_number: Optional[int] = None,
    existing_titles: Optional[List[str]] = None,
    reference_video_title: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Gera ideias de vídeo via LLM. Usado pelo endpoint /generate-ideas e pelo starter (Meu Lançamento).
    Retorna {"ideas": [...], "metadata": {...}}.
    existing_titles: títulos já usados em outros dias para evitar repetição.
    reference_video_title: título do vídeo Outlier para modelagem estrutural das ideias.
    """
    llm_service = get_llm_service(db)
    lang_l = (language or "").strip().lower()
    wants_romanized = (
        lang_l.startswith("hi")
        or lang_l.startswith("hindi")
        or lang_l.startswith("ur")
        or lang_l.startswith("urdu")
        or lang_l.startswith("ja")
        or lang_l.startswith("japanese")
        or lang_l.startswith("zh")
        or lang_l.startswith("chinese")
        or lang_l.startswith("ko")
        or lang_l.startswith("korean")
    )
    forbidden_script_re = re.compile(
        r"[\u0900-\u097F\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\u3040-\u309F\u30A0-\u30FF\u3400-\u4DBF\u4E00-\u9FFF\uAC00-\uD7AF]"
    )
    language_instruction = build_script_language_instruction(language)
    if wants_romanized:
        language_instruction += (
            "\n\nREGRA CRÍTICA (SEM EXCEÇÃO): gere as IDEIAS usando SOMENTE caracteres LATINOS (romanização). "
            "PROIBIDO qualquer escrita nativa (Devanagari, árabe/urdu, japonês, chinês, coreano). "
            "Escreva foneticamente no alfabeto latino (ex.: Romaji / Pinyin / romanized Urdu / Hinglish)."
        )
    day_context = ""
    if day_number is not None and 9 <= day_number <= 18:
        day_context = f"\nEste bloco é para o Dia {day_number - 8} de 10 da sequência de vídeos."
    avoid_context = ""
    if existing_titles:
        avoid_context = "\nNÃO repita temas ou títulos já usados nestes dias anteriores:\n" + "\n".join(f"- {t}" for t in existing_titles[:30])
    modeling_context = ""
    base_instruction = f"Gere {count} ideias virais para {content_type} sobre {subniche} no nicho de {niche}."
    if reference_video_title:
        modeling_context = (
            f"\n\nMODELAGEM — Vídeo de referência (estrutura viral): \"{reference_video_title}\"."
            f"\n- Copie o FORMATO de curiosidade/retenção e o tipo de gatilho mental (Curiosidade, Medo, Ganho, Autoridade…), não o tema literal nem exemplos do vídeo fonte."
            f"\n- O canal é sobre o NICHO \"{niche}\" / \"{subniche}\" — todas as ideias devem servir ESSE nicho no idioma de saída, mesmo que o vídeo de referência seja outro idioma ou pareça outro assunto."
            f"\n- Varie o ângulo entre as {count} ideias (ângulo, formato, subtema), mantendo coerência com o nicho."
            f"\n\n{cross_language_modeling_rules(script_output_display_en(language), niche, subniche)}"
        )
        base_instruction = (
            f"Gere {count} ideias virais para {content_type} MODELADAS no vídeo de referência \"{reference_video_title}\"."
        )
    prompt = (
        f"{language_instruction}\n\n"
        f"{base_instruction}"
        f"{day_context}{avoid_context}{modeling_context}\n\n"
        f"Regras:\n"
        f"- Cada ideia deve ser UNICA e DIFERENTE (angulos, temas ou formatos distintos).\n"
        f"- Escreva o titulo DIRETAMENTE, sem prefixos.\n"
        f"- Sem texto introdutorio. Comece direto pela primeira ideia.\n"
        f"- Sem markdown: sem **, sem ##, sem *.\n\n"
        f"Use EXATAMENTE este formato para cada ideia ({count} vezes no total):\n\n"
        f"IDEIA 1:\n"
        f"TITULO: (titulo do video)\n"
        f"DESCRICAO: (descricao de 2 a 4 frases)\n"
        f"VIRAL: (numero de 1 a 100)\n"
        f"VIEWS: (ex: 50K-200K)\n"
        f"DIFICULDADE: (easy, medium ou hard)\n\n"
        + "".join(
            f"IDEIA {i}:\nTITULO: ...\nDESCRICAO: ...\nVIRAL: ...\nVIEWS: ...\nDIFICULDADE: ...\n\n"
            for i in range(2, count + 1)
        )
    )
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
    if wants_romanized and forbidden_script_re.search(content or ""):
        prompt_retry = (
            prompt
            + "\n\nFINAL WARNING: OUTPUT MUST BE LATIN CHARACTERS ONLY (romanization). "
            + "DO NOT OUTPUT ANY DEVANAGARI/ARABIC/CJK/HANGUL CHARACTERS. "
            + "Spell phonetically in Latin.\n"
        )
        result = llm_service.generate_content(
            user_id=user_id,
            prompt=prompt_retry,
            request_type="idea_generation",
            max_tokens=1500,
            temperature=0.65,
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
            "language": normalize_script_language_tag(language),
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
        hidden = get_hidden_llm_provider_ids(db)
        providers = [
            p for p in llm_service.get_available_providers()
            if str(p.get("name") or "").strip().lower() not in hidden
        ]
        return [LLMProviderSchema(**provider) for provider in providers]
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error fetching providers: {str(e)}"
        )


class ScriptEngineByokOption(BaseModel):
    id: str
    label: str
    provider: str
    model: str
    display_name: str = Field(
        "",
        description="Nome amigável do provedor (ex.: Google Gemini, Groq), igual ao BYOK em Configurações.",
    )


def build_script_engine_byok_option_rows(raw: List[Dict[str, Any]]) -> List[ScriptEngineByokOption]:
    """
    Uma linha por config BYOK ativa e ligada (`is_enabled`), ordenada por provedor e prioridade.
    Rótulo usa `display_name` do catálogo (Gemini, Groq, …); chaves repetidas sem nome ganham sufixo ·2, ·3…
    """
    from collections import Counter

    enabled = [x for x in raw if _coerce_custom_settings_enabled(x.get("is_enabled", True))]
    enabled.sort(
        key=lambda x: (
            str(x.get("display_name") or x.get("provider") or "").lower(),
            int(x.get("sort_order") or 0),
            str(x.get("id") or ""),
        )
    )

    def base_label(x: Dict[str, Any]) -> str:
        display = (x.get("display_name") or x.get("provider") or "BYOK").strip()
        cn = (x.get("config_name") or "").strip()
        model = (x.get("model") or "").strip()
        if cn:
            return f"{display} — {cn}"
        if model:
            return f"{display} — {model}"
        return display

    bases = [base_label(x) for x in enabled]
    tally = Counter(bases)
    seen = Counter()
    out: List[ScriptEngineByokOption] = []
    for x in enabled:
        base = base_label(x)
        seen[base] += 1
        if tally[base] > 1:
            label = f"{base} · {seen[base]}"
        else:
            label = base
        disp = str(x.get("display_name") or x.get("provider") or "").strip()
        out.append(
            ScriptEngineByokOption(
                id=str(x["id"]),
                label=label,
                provider=str(x.get("provider") or ""),
                model=str(x.get("model") or ""),
                display_name=disp,
            )
        )
    return out


class ScriptEngineOptionsResponse(BaseModel):
    """Opções para o utilizador escolher a IA ao gerar roteiro (BYOK + RunPod plataforma)."""

    byok_configs: List[ScriptEngineByokOption]
    platform_runpod_available: bool


@router.get("/script-engine-options", response_model=ScriptEngineOptionsResponse)
def get_script_engine_options(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Lista cada config BYOK ativa (Gemini, Groq, OpenAI, …) para escolher antes de gerar o roteiro,
    mais se RunPod da plataforma está disponível (Pro/Enterprise + chave no Admin).
    """
    llm_service = get_llm_service(db)
    raw = llm_service.get_user_llm_configs(str(current_user.id))
    byok = build_script_engine_byok_option_rows(raw)
    plat = (
        subscription_allows_platform_script_runpod(current_user.subscription_plan)
        and platform_script_runpod_api_key_configured(db)
        and resolve_platform_script_runpod_llm_config(db) is not None
    )
    return ScriptEngineOptionsResponse(byok_configs=byok, platform_runpod_available=bool(plat))


@router.post("/configs", response_model=LLMConfigResponse)
def create_llm_config(
    config_data: LLMConfigCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Cria uma nova configuração BYOK (permite várias chaves do mesmo provedor).
    Para editar uma existente, use PATCH /configs/{config_id}.
    """
    try:
        llm_service = get_llm_service(db)
        config = llm_service.create_user_llm_config(
            user_id=str(current_user.id),
            provider=config_data.provider,
            api_key=config_data.api_key,
            model=config_data.model,
            config_name=config_data.config_name,
            custom_settings=config_data.custom_settings,
        )
        return _user_llm_to_response(config, llm_service)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Error saving LLM config: {str(e)}"
        )


@router.patch("/configs/{config_id}", response_model=LLMConfigResponse)
def patch_llm_config(
    config_id: str,
    body: LLMConfigUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Atualiza provedor, modelo, chave e/ou nome amigável de uma config existente."""
    try:
        llm_service = get_llm_service(db)
        patch = body.model_dump(exclude_unset=True)
        if not patch:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Nenhum campo para atualizar")
        config = llm_service.update_user_llm_config_from_patch(
            str(current_user.id), config_id, patch
        )
        return _user_llm_to_response(config, llm_service)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="LLM config not found")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Error updating LLM config: {str(e)}",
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


class LLMConfigOrderBody(BaseModel):
    ordered_ids: List[str] = Field(
        ...,
        min_length=1,
        description="UUIDs de todas as configs ativas do usuário, na ordem de tentativa (primeiro = maior prioridade).",
    )


@router.put("/configs/order")
def reorder_llm_configs(
    body: LLMConfigOrderBody,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Define a ordem em que o sistema tenta cada chave BYOK ao gerar conteúdo (fallback automático).
    Deve incluir todos os ids retornados em GET /configs, sem duplicatas.
    """
    try:
        llm_service = get_llm_service(db)
        llm_service.reorder_user_llm_configs(str(current_user.id), body.ordered_ids)
        return {"ok": True}
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error reordering LLM configs: {str(e)}",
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
            config_name=config.get("config_name"),
            model=config["model"],
            available_models=config["available_models"],
            custom_settings=config["custom_settings"],
            last_used_at=config["last_used_at"],
            created_at=config["created_at"],
            is_enabled=config.get("is_enabled", True),
            is_primary=config.get("is_primary", False),
            sort_order=int(config.get("sort_order", 0) or 0),
            api_key=api_key,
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


@router.patch("/configs/{config_id}/toggle", response_model=Dict[str, Any])
def toggle_llm_config(
    config_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Ativa ou desativa um provider LLM sem excluí-lo.
    Retorna {"id": str, "is_enabled": bool}.
    """
    try:
        llm_service = get_llm_service(db)
        result = llm_service.toggle_user_llm_config(str(current_user.id), config_id)
        return result
    except ValueError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="LLM config not found")
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error toggling LLM config: {str(e)}",
        )


@router.patch("/configs/{config_id}/set-primary", response_model=Dict[str, Any])
def set_primary_llm_config(
    config_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Marca como padrão (badge) e move a config para o topo da fila de tentativa (mesma ideia que arrastar para 1º).
    Remove a flag de padrão dos demais.
    Retorna {"id": str, "is_primary": bool}.
    """
    try:
        llm_service = get_llm_service(db)
        result = llm_service.set_primary_llm_config(str(current_user.id), config_id)
        return result
    except ValueError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="LLM config not found")
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error setting primary LLM config: {str(e)}",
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
    except AllLLMProvidersFailedError as e:
        # Mesma semântica que POST /test-connection: BYOK/upstream falhou, não bug da API.
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(e),
        ) from e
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
    config_data: LLMTestConnectionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Testa conexão com provedor LLM sem salvar configuração.
    Com `config_id`, testa apenas essa linha BYOK (útil para várias chaves com o mesmo modelo).
    """
    cid = (config_data.config_id or "").strip() or None
    try:
        if str(config_data.provider or "").strip().lower() == "runpod":
            return JSONResponse(
                status_code=status.HTTP_400_BAD_REQUEST,
                content={
                    "success": False,
                    "provider": config_data.provider,
                    "model": config_data.model,
                    "config_id": cid,
                    "error": "RunPod não é cadastrável como BYOK. A refinaria RunPod usa a chave definida no Admin.",
                },
            )
        llm_service = get_llm_service(db)
        # Testar geração simples
        result = llm_service.generate_content(
            user_id=str(current_user.id),
            prompt="Hello! This is a connection test. Please respond with 'Connection successful!'",
            request_type="connection_test",
            provider=config_data.provider,
            model=config_data.model,
            # Margem para modelos com thinking (Gemini 2.5+) e respostas curtas sem corpo vazio.
            max_tokens=256,
            temperature=0.1,
            connection_test_filter=True,
            connection_test_config_id=cid,
        )
        
        return {
            "success": True,
            "provider": config_data.provider,
            "model": config_data.model,
            "config_id": result.get("config_id"),
            "test_response": result["content"],
            "response_time_ms": result["response_time_ms"],
            "cost_usd": result["cost_usd"]
        }
        
    except AllLLMProvidersFailedError as e:
        # 502: falha do upstream (BYOK / RunPod / Gemini), não “erro de validação” do pedido.
        return JSONResponse(
            status_code=status.HTTP_502_BAD_GATEWAY,
            content={
                "success": False,
                "provider": config_data.provider,
                "model": config_data.model,
                "config_id": cid,
                "error": str(e),
                "original_error": str(e.original),
                "configs_tried": getattr(e, "configs_tried", 0),
            },
        )
    except ValueError as e:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={
                "success": False,
                "provider": config_data.provider,
                "model": config_data.model,
                "config_id": cid,
                "error": str(e),
            },
        )
    except Exception as e:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "success": False,
                "provider": config_data.provider,
                "model": config_data.model,
                "config_id": cid,
                "error": str(e),
            },
        )


# Endpoints específicos para o Starter AI
@router.post("/generate-script", response_model=ScriptGenerationResponse)
def generate_video_script(
    request_data: ScriptGenerationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    _: None = Depends(rate_limit_generation),
):
    """
    Gera script para vídeo usando LLM do usuário (uma chamada; respeita max_tokens / max_words).

    Resposta (`ScriptGenerationResponse`): `metadata` pode incluir `retention_validation` quando o fluxo
    repassa beats PicoClaw (Meu Lançamento / pipeline Expert); ver schema OpenAPI.
    """
    try:
        llm_service = get_llm_service(db)
        allow_rp = subscription_allows_platform_script_runpod(current_user.subscription_plan)
        if request_data.use_platform_runpod:
            if not allow_rp:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="RunPod da plataforma está disponível apenas nos planos Pro e Enterprise.",
                )
            if not platform_script_runpod_api_key_configured(db) or not resolve_platform_script_runpod_llm_config(
                db
            ):
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="RunPod da plataforma não está configurado. Defina a chave em Admin → Integração RunPod.",
                )

        from app.api.script_locale_access import resolve_and_check_script_locale

        eff_lang = resolve_and_check_script_locale(db, request_data.language, default="pt-BR")
        eff_lang_l = (eff_lang or "").strip().lower()
        wants_romanized = (
            eff_lang_l.startswith("hi")
            or eff_lang_l.startswith("hindi")
            or eff_lang_l.startswith("ur")
            or eff_lang_l.startswith("urdu")
            or eff_lang_l.startswith("ja")
            or eff_lang_l.startswith("japanese")
            or eff_lang_l.startswith("zh")
            or eff_lang_l.startswith("chinese")
            or eff_lang_l.startswith("ko")
            or eff_lang_l.startswith("korean")
        )
        forbidden_script_re = re.compile(r"[\u0900-\u097F\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\u3040-\u309F\u30A0-\u30FF\u3400-\u4DBF\u4E00-\u9FFF\uAC00-\uD7AF]")
        language_instruction = build_script_language_instruction(eff_lang)
        if wants_romanized:
            language_instruction += (
                "\n\nREGRA CRÍTICA (SEM EXCEÇÃO): gere o roteiro usando SOMENTE caracteres LATINOS (romanização). "
                "PROIBIDO qualquer escrita nativa (Devanagari, árabe/urdu, japonês, chinês, coreano). "
                "Escreva foneticamente no alfabeto latino (ex.: Romaji / Pinyin / romanized Urdu / Hinglish)."
            )
        _out_display = script_output_display_en(eff_lang)
        modeling_block = _build_modeling_block(
            reference_video_title=request_data.reference_video_title,
            hook_style=request_data.hook_style,
            niche=request_data.niche,
            subniche=request_data.subniche,
            output_language_display_en=_out_display,
        )
        hook_style_label = request_data.hook_style or "beneficio"
        hook_template = HOOK_TEMPLATES.get(hook_style_label, "")

        retention_extra = RETENTION_HARDCORE_EXTRA if (request_data.retention_level or "").lower() == "hardcore" else ""

        word_limit_instruction = ""
        if request_data.max_words:
            word_limit_instruction = (
                f"LIMITE MÁXIMO DE PALAVRAS: {request_data.max_words}. NÃO ULTRAPASSE ESTE LIMITE. Seja conciso e direto.\n"
            )

        professional_extra = _professional_script_prompt_extra(
            language=eff_lang,
            niche=request_data.niche,
            subniche=request_data.subniche,
            max_words=request_data.max_words,
        )

        prompt = f"""
{language_instruction}

{RETENTION_COPYWRITER_RULES}
{retention_extra}
{modeling_block}
{word_limit_instruction}
{professional_extra}

ESTILO DE GANCHO SOLICITADO: {hook_style_label}
Template de referência: {hook_template}
NICHO: {request_data.niche} / {request_data.subniche}
IMPORTANTE: Use exemplos e analogias que reflitam EXATAMENTE este nicho. NUNCA use exemplos de aviação, aviões, aeronaves ou similares, exceto se o nicho for sobre isso.
Duração alvo: {request_data.duration_minutes} minutos.
Estilo do vídeo: {request_data.style or 'educational'}
"""
        if request_data.reference_video_title:
            prompt += f"\nVÍDEO DE REFERÊNCIA (modele a espinha dorsal, não copie): {request_data.reference_video_title}\n"
        if request_data.topic or request_data.idea_description:
            prompt += f"""
Baseie o conteúdo nesta ideia:
Título/tema: {request_data.topic or 'Não especificado'}
Descrição: {request_data.idea_description or 'Não especificada'}
"""
        prompt += """
ESTRUTURE o roteiro OBRIGATORIAMENTE nestes 4 blocos com os marcadores exatos (para depois separarmos o áudio):

[GANCHO]
(primeiros 15-45 segundos — soco no estômago: dor ou promessa. SEM "Neste vídeo" ou "Olá". Não antecipe aqui a lista inteira de itens do título.)

[DESENVOLVIMENTO]
(contexto e credibilidade — ~60s. Onde o espectador sofre hoje? Sem enumerar todos os hacks/itens; isso vai no bloco seguinte.)

[CONTEÚDO PRINCIPAL]
(toda a substância: pontos, números, ensino; punchline a cada ~30s onde fizer sentido.)

[FECHAMENTO]
(síntese breve + CTA que cria loop. NÃO repita a lista completa do conteúdo principal.)

Use apenas texto puro: sem HTML, sem markdown. Parágrafos curtos (máx. 2 frases) para o narrador não perder o fôlego.
"""

        result = llm_service.generate_content(
            user_id=str(current_user.id),
            prompt=prompt,
            request_type="script_generation",
            max_tokens=request_data.max_tokens or 2000,
            temperature=request_data.temperature or 0.7,
            preferred_llm_config_id=(None if request_data.use_platform_runpod else request_data.llm_config_id),
            use_platform_runpod=bool(request_data.use_platform_runpod),
            allow_platform_runpod=allow_rp,
        )

        raw_script = result["content"] or ""
        if wants_romanized and forbidden_script_re.search(raw_script or ""):
            # Retry once forcing Latin-only (Hinglish) when the model outputs Devanagari/Arabic scripts.
            prompt_retry = (
                prompt
                + "\n\nFINAL WARNING: OUTPUT MUST BE LATIN CHARACTERS ONLY. "
                + "DO NOT OUTPUT ANY DEVANAGARI/ARABIC/CJK/HANGUL CHARACTERS. "
                + "If unsure, spell phonetically in Latin.\n"
            )
            result = llm_service.generate_content(
                user_id=str(current_user.id),
                prompt=prompt_retry,
                request_type="script_generation",
                max_tokens=request_data.max_tokens or 2000,
                temperature=min(0.55, (request_data.temperature or 0.7)),
                preferred_llm_config_id=(None if request_data.use_platform_runpod else request_data.llm_config_id),
                use_platform_runpod=bool(request_data.use_platform_runpod),
                allow_platform_runpod=allow_rp,
            )
            raw_script = result["content"] or ""
        narration_ready_text = get_clean_narration_text(raw_script)

        word_count = len(narration_ready_text.split())
        exceeded_limit = bool(request_data.max_words and word_count > request_data.max_words)

        return {
            "script": raw_script,
            "formatted_script": raw_script,
            "narration_ready_text": narration_ready_text,
            "metadata": {
                "niche": request_data.niche,
                "subniche": request_data.subniche,
                "duration_minutes": request_data.duration_minutes,
                "style": request_data.style or "educational",
                "language": eff_lang,
                "provider": result["provider"],
                "model": result["model"],
                "tokens_used": result["tokens_used"],
                "cost_usd": result["cost_usd"],
                "reference_video_title": request_data.reference_video_title,
                "hook_style": request_data.hook_style,
                "modeled": bool(request_data.reference_video_title),
                "retention_level": request_data.retention_level or "default",
                "word_count": word_count,
                "word_limit": request_data.max_words,
                "exceeded_limit": exceeded_limit,
                "script_pipeline": "single_call",
            },
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error generating script: {str(e)}"
        )


# Motor F: Scene Visualizer — canal dark (retenção + monetização)
VISUAL_SCRIPT_SYSTEM = """You are an aggressive Visual Director for high-retention Dark / faceless YouTube (monetization-focused).

OBJECTIVE: retention + RPM — varied visual rhythm (human-like pacing); a new cut-worthy idea every beat. Never be lazy and reuse the same visual idea across consecutive scenes.

TARGET_SCENE_COUNT: You will receive an exact number. Output EXACTLY that many scenes (±2 only if word boundaries force it). Each scene = one row in the production guide (typical voice span ~4–9s at ~155 wpm — vary duration; NEVER identical duration on consecutive scenes). One scene = one UNIQUE image prompt (still frame) + one UNIQUE video_prompt_en + one UNIQUE stock search query.

PACING (timestamp_estimated = contiguous timeline, no gaps/overlap; first scene MUST start at 0:00, not 0:05 or 0:10):
- Early hook: faster beats; still ONE distinct visual per scene.
- Main body: variable beat length (about 4–9s); prefer cutting after sentence-ending punctuation (. ! ?) or natural phrase boundaries — avoid a metronome-like grid.
- Close: slightly slower beats OK, but still NO duplicate consecutive prompts.

Rules — timestamp_estimated, audio_segment:
- "M:SS-M:SS" or "MM:SS-MM:SS", sequential; each segment length MUST differ from the previous (no fixed 5.00s/7.00s ladder).
- audio_segment: ONLY words from the AUDIO SCRIPT below, in order — about one phrase per beat (~10–22 words at ~155 wpm; length follows the phrase, not a timer).

Rules — scene_prompt_en (IMAGE / Midjourney-DALL-E style):
- ONE English line per scene; must match THAT beat only.
- FORBIDDEN: copying the same line as the previous scene. If the topic continues, CHANGE camera angle, framing, or focal object (examples: wide shot → close-up → top-down → hands only → silhouette → environment insert).
- Include when fitting: 8k, cinematic lighting, dramatic contrast, photorealistic; dark tech mood.
- Decompose long ideas into steps: e.g. theme "financial future" → scene A clock blur, scene B chart line rising, scene C person horizon — not the same clock four times.

Rules — stock_video_query (Pexels/Pixabay search; NOT the image prompt):
- 4–12 words; concrete nouns and actions; NO "8k", NO "cinematic lighting", NO copying scene_prompt_en verbatim.
- FORBIDDEN: repeating the same stock_video_query as the previous scene (case-insensitive near-duplicate). If the theme persists, shift focus: action vs object vs environment vs B-roll insert (e.g. "man typing laptop office" then "mechanical keyboard close up" then "open plan office wide").
- Prefer searchable phrases: "silver coins stacking slow motion", "stock ticker red numbers night", not abstract words like "success" alone.

Rules — video_prompt_en (AI text-to-video: Runway, Pika, Kling, Luma, etc.):
- English; 1-3 short sentences (about 30-140 words). Describe MOTION, CAMERA (slow push-in, pan left, dolly, handheld, orbit), and SUBJECT action OVER TIME. This is a CLIP, not a single keyframe.
- The image prompt (scene_prompt_en) = one frozen frame. video_prompt_en = what moves and how — must NOT be a copy-paste of scene_prompt_en. If the same subject continues, change camera or action (e.g. wide → close-up, static → parallax).
- FORBIDDEN: repeating the same video_prompt_en as the previous scene. FORBIDDEN: only pasting "8k, cinematic lighting" without motion verbs.
- OK: words like "slow motion", "gimbal", "rack focus", "aerial drone descending".

Return EITHER a JSON array [...] OR {{"scenes": [...]}}. No markdown fences, no preamble or meta commentary.

CRITICAL: Never output assistant meta ("I'm ready", "provide the script", "TEXT TO EXPAND"). Only the narrator's words in audio_segment."""

# Guia visual: roteiros longos (ex. 20+ min) usam **vários** pedidos `generate_content` em sequência
# (até ~_VISUAL_SCRIPT_SCENES_PER_LLM_CALL cenas por pedido). Cada pedido tem filtro estrito
# (cenas ≥ meta do segmento − 2). Se **qualquer** segmento falhar em todos os BYOK, não há
# guia parcial — o utilizador recebe erro claro. BYOK: Gemini → OpenAI → … (reordenação no hybrid).
_VISUAL_SCRIPT_WPM = 155.0
_KIT_VIRAL_GUIDE_BEAT_SECONDS = 7
_WORDS_PER_GUIDE_ROW = max(8, round(_VISUAL_SCRIPT_WPM * _KIT_VIRAL_GUIDE_BEAT_SECONDS / 60))
# Máximo de cenas por chamada LLM (evita JSON truncado; roteiros longos = mais chamadas).
_VISUAL_SCRIPT_SCENES_PER_LLM_CALL = 18
# Teto de cenas do guia (~20 min de voz ≈ 3100+ palavras → centenas de batidas).
_VISUAL_SCRIPT_MAX_TARGET_SCENES = 500
# Roteiro de entrada: evita truncar vídeos longos no prompt.
_VISUAL_SCRIPT_MAX_INPUT_CHARS = 120_000


def _distribute_int_across_chunks(total: int, n_chunks: int) -> List[int]:
    """Reparte `total` em `n_chunks` inteiros não negativos que somam `total`."""
    if n_chunks <= 0:
        return []
    if total <= 0:
        return [0] * n_chunks
    base = total // n_chunks
    rem = total % n_chunks
    return [base + (1 if i < rem else 0) for i in range(n_chunks)]


def _voice_time_mmss(voice_sec: float) -> str:
    s = max(0, int(round(voice_sec)))
    m, sec = s // 60, s % 60
    return f"{m}:{sec:02d}"


def _visual_script_targets(word_count: int) -> tuple[int, float, float]:
    """
    Número de cenas = batidas do guia Kit Viral (~7s de fala, _WORDS_PER_GUIDE_ROW palavras a ~155 wpm),
    igual ao cálculo em kit-viral-dashboard (GUIDE_MAX_WORDS_PER_ROW). Teto _VISUAL_SCRIPT_MAX_TARGET_SCENES.
    """
    wpm = 155.0
    if word_count <= 0:
        return 8, 0.0, 0.0
    duration_min = word_count / wpm
    duration_sec = duration_min * 60.0
    beats = max(1, (word_count + _WORDS_PER_GUIDE_ROW - 1) // _WORDS_PER_GUIDE_ROW)
    target = min(_VISUAL_SCRIPT_MAX_TARGET_SCENES, max(8, beats))
    return target, duration_min, duration_sec


def _visual_script_max_tokens(target_scenes: int) -> int:
    """Orçamento de saída numa tacada só (~280 tok/cena); teto alto para Gemini/OpenAI."""
    return min(65536, max(16384, target_scenes * 280))


def _unwrap_visual_script_markdown(text: str) -> str:
    """Remove cercas ```json ... ``` (ou só abertura se a resposta foi truncada antes do fecho)."""
    t = (text or "").strip()
    if not t:
        return ""
    t = re.sub(r"^```(?:json)?\s*", "", t, count=1, flags=re.IGNORECASE | re.MULTILINE)
    t = re.sub(r"\s*```\s*$", "", t, count=1)
    return t.strip()


def _parse_visual_scenes_scan_objects(raw: str) -> List[dict]:
    """
    Recupera objetos de cena completos quando o array JSON foi truncado (sem ']' final).
    Percorre o texto com JSONDecoder.raw_decode a partir de cada '{'.
    """
    decoder = json.JSONDecoder()
    scenes: List[dict] = []
    i = 0
    n = len(raw)
    while i < n:
        c = raw[i]
        if c in " \t\n\r,":
            i += 1
            continue
        if c != "{":
            i += 1
            continue
        try:
            obj, end = decoder.raw_decode(raw, i)
        except json.JSONDecodeError:
            i += 1
            continue
        if isinstance(obj, dict) and (
            obj.get("scene_prompt_en") is not None
            or obj.get("timestamp_estimated") is not None
            or obj.get("prompt") is not None
        ):
            scenes.append(obj)
        i = max(end, i + 1)
    return scenes


def _parse_visual_scenes_from_llm(content: str) -> List[dict]:
    """Extrai lista de cenas do retorno da LLM (JSON array, objeto com scenes, ou JSON embutido em texto)."""
    raw = _unwrap_visual_script_markdown((content or "").strip())
    if not raw:
        return []

    def _coerce_scenes(data: Any) -> List[dict]:
        if isinstance(data, list):
            return [x for x in data if isinstance(x, dict)]
        if isinstance(data, dict):
            sc = data.get("scenes")
            if isinstance(sc, list):
                return [x for x in sc if isinstance(x, dict)]
        return []

    try:
        got = _coerce_scenes(json.loads(raw))
        if got:
            return got
    except json.JSONDecodeError:
        pass

    decoder = json.JSONDecoder()
    for opener in "[{":
        idx = 0
        while True:
            i = raw.find(opener, idx)
            if i < 0:
                break
            try:
                data, _end = decoder.raw_decode(raw, i)
                got = _coerce_scenes(data)
                if got:
                    return got
            except json.JSONDecodeError:
                pass
            idx = i + 1

    scanned = _parse_visual_scenes_scan_objects(raw)
    return scanned


def _stock_fallback_from_image_prompt(prompt_en: str) -> str:
    """Kits antigos / JSON sem stock_video_query: termos pesquisáveis (remove ruído típico de prompt MJ)."""
    s = re.sub(r"\s+", " ", (prompt_en or "").strip())
    if not s:
        return ""
    noise = (
        r"\b8k\b|\b4k\b|\buhd\b|photorealistic|cinematic\s+lighting|dramatic\s+contrast|"
        r"dark\s+tech\s+aesthetic|highly\s+detailed|masterpiece|ultra\s+realistic"
    )
    s = re.sub(noise, " ", s, flags=re.I)
    s = re.sub(r"\s+", " ", s).strip(" ,.")
    words = s.split()[:12]
    return " ".join(words)


def _normalize_visual_scene_dict(item: dict) -> dict:
    """Aceita aliases comuns de modelo (prompt, scene_prompt) para scene_prompt_en."""
    if not isinstance(item, dict):
        return item
    out = dict(item)
    raw_en = out.get("scene_prompt_en") or out.get("prompt") or out.get("scene_prompt") or out.get("b_roll")
    en = (str(raw_en).strip() if raw_en is not None else "")
    if en:
        out["scene_prompt_en"] = en
    raw_sv = (
        out.get("stock_video_query")
        or out.get("stockVideoQuery")
        or out.get("video_stock_query")
        or out.get("stock_search_query")
        or out.get("pexels_query")
    )
    if raw_sv is not None and str(raw_sv).strip():
        out["stock_video_query"] = str(raw_sv).strip()
    raw_vp = (
        out.get("video_prompt_en")
        or out.get("videoPromptEn")
        or out.get("ai_video_prompt")
        or out.get("ai_video_prompt_en")
        or out.get("t2v_prompt")
        or out.get("text_to_video_prompt")
    )
    if raw_vp is not None and str(raw_vp).strip():
        out["video_prompt_en"] = str(raw_vp).strip()
    return out


def _resolved_stock_video_query(item: dict, prompt_en: str) -> str:
    v = (item.get("stock_video_query") or "").strip()
    if v:
        return v
    return _stock_fallback_from_image_prompt(prompt_en)


def _build_visual_scene_items_from_parsed(
    parsed: List[dict],
    scene_index_offset: int = 0,
) -> List[VisualSceneItem]:
    parsed = [_normalize_visual_scene_dict(x) for x in parsed if isinstance(x, dict)]
    scenes: List[VisualSceneItem] = []
    for i, item in enumerate(parsed):
        if not isinstance(item, dict):
            continue
        idx = scene_index_offset + i
        ts = (item.get("timestamp_estimated") or "").strip() or format_jittered_fallback_timestamp(idx)
        audio = (item.get("audio_segment") or "").strip() or "—"
        prompt_en = (item.get("scene_prompt_en") or "").strip() or "—"
        if prompt_en and prompt_en != "—":
            scenes.append(
                VisualSceneItem(
                    timestamp_estimated=ts,
                    audio_segment=audio,
                    scene_prompt_en=prompt_en,
                    stock_video_query=_resolved_stock_video_query(item, prompt_en),
                    video_prompt_en=(item.get("video_prompt_en") or "").strip(),
                )
            )
    if not scenes and parsed:
        for i, item in enumerate(parsed):
            if isinstance(item, dict):
                idx = scene_index_offset + i
                scenes.append(
                    VisualSceneItem(
                        timestamp_estimated=item.get(
                            "timestamp_estimated", format_jittered_fallback_timestamp(idx)
                        ),
                        audio_segment=item.get("audio_segment", "—"),
                        scene_prompt_en=item.get("scene_prompt_en", "—"),
                        stock_video_query=_resolved_stock_video_query(
                            item, str(item.get("scene_prompt_en") or "")
                        ),
                        video_prompt_en=(item.get("video_prompt_en") or "").strip(),
                    )
                )
    return scenes


def _normalize_scene_prompt_fingerprint(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").lower().strip())[:240]


def _visual_scenes_degenerate(scenes: List[VisualSceneItem], target_scenes: int) -> bool:
    """Poucas cenas vs. meta, ou o mesmo prompt copiado em todas as linhas."""
    if not scenes:
        return False
    min_ok = max(6, min(target_scenes, max(6, target_scenes // 3)))
    if len(scenes) < min_ok:
        return True
    prompts = [
        _normalize_scene_prompt_fingerprint(s.scene_prompt_en)
        for s in scenes
        if (s.scene_prompt_en or "").strip() not in ("", "—")
    ]
    if len(prompts) >= 3 and len(set(prompts)) == 1:
        return True
    return False


def _visual_script_chunk_accept_factory(target_scenes_chunk: int) -> Callable[[Dict[str, Any]], bool]:
    """Rejeita truncamento: exige pelo menos (meta do segmento − 2) cenas, alinhado ao ±2 do system prompt."""

    def accept(cand: Dict[str, Any]) -> bool:
        raw = (cand.get("content") or "").strip()
        if not raw:
            return False
        n = len([x for x in _parse_visual_scenes_from_llm(raw) if isinstance(x, dict)])
        need = max(1, target_scenes_chunk - 2)
        return n >= need

    return accept


def _run_visual_script_llm_chunk(
    llm_service: HybridLLMService,
    user_id: str,
    script_chunk: str,
    target_scenes: int,
    wc_chunk: int,
    est_min_c: float,
    est_sec_c: float,
    scene_index_offset: int,
    *,
    segment_index: int = 0,
    n_segments: int = 1,
    voice_time_start_sec: float = 0.0,
    prompt_suffix: str = "",
    picoclaw_mode: bool = False,
    temperature: float = 0.35,
    accept_llm_result: Optional[Callable[[Dict[str, Any]], bool]] = None,
) -> tuple[List[VisualSceneItem], str]:
    max_out = _visual_script_max_tokens(target_scenes)
    suffix = f"\n{prompt_suffix.strip()}\n" if prompt_suffix.strip() else ""
    if picoclaw_mode:
        if n_segments <= 1 or segment_index == 0:
            timeline_rule = (
                "TIMELINE (PICOCLAW / retention): Each paragraph in AUDIO SCRIPT starts with M:SS-M:SS from "
                "reference-video modeling. Every timestamp_estimated MUST fall inside that paragraph's window; "
                "do not substitute an artificial grid. Scene order = paragraph order."
            )
        else:
            t0 = _voice_time_mmss(voice_time_start_sec)
            timeline_rule = (
                f"TIMELINE (PICOCLAW): Segment {segment_index + 1} of {n_segments}. First scene here aligns near "
                f"**{t0}** per paragraph markers in AUDIO SCRIPT; contiguous with the previous segment (no gap/overlap)."
            )
    elif n_segments <= 1 or segment_index == 0:
        timeline_rule = (
            "TIMELINE: This is the **first** part of the full script. The **first** scene's "
            "timestamp_estimated must **start** at 0:00 (full video start)."
        )
    else:
        t0 = _voice_time_mmss(voice_time_start_sec)
        timeline_rule = (
            f"TIMELINE: This is **segment {segment_index + 1} of {n_segments}** of the SAME full video. "
            f"Do **NOT** reset the clock to 0:00. The first row's timestamp_estimated must **start** "
            f"around **{t0}** (contiguous voice timeline after the previous segment; no gap, no overlap)."
        )
    prompt = f"""{VISUAL_SCRIPT_SYSTEM}

SCRIPT_METRICS (use these numbers; do not invent a different scene count):
- Word count (approx): {wc_chunk}
- Estimated voice duration at ~155 wpm: {est_min_c:.2f} minutes ({est_sec_c:.0f} seconds)
- TARGET_SCENE_COUNT: {target_scenes} scenes — output EXACTLY this many (±2 only if word boundaries force it). Matches Kit Viral guide rows (variable ~4–9s beats, not fixed).
- {timeline_rule}

AUDIO SCRIPT (this segment only — cover it fully in order):
---
{script_chunk}
---
{suffix}
Output valid JSON now (array or object with "scenes"), about {target_scenes} scenes:"""

    result = llm_service.generate_content(
        user_id=user_id,
        prompt=prompt,
        request_type="visual_script_generation",
        max_tokens=max_out,
        temperature=temperature,
        accept_llm_result=accept_llm_result,
    )
    raw = result.get("content") or ""
    parsed = _parse_visual_scenes_from_llm(raw)
    items = [x for x in parsed if isinstance(x, dict)]
    scenes = _build_visual_scene_items_from_parsed(items, scene_index_offset)
    return scenes, raw


@router.post("/generate-visual-script", response_model=VisualScriptResponse)
def generate_visual_script(
    request_data: VisualScriptRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    _: None = Depends(rate_limit_generation),
):
    """
    Motor F: guia de cenas para retenção (canal dark).

    Se o roteiro tiver batidas PicoClaw (`m:ss-mm:ss` por parágrafo), o número de cenas e os
    segmentos enviados ao LLM seguem **essas batidas**, não um corte fixo por palavra.
    Caso contrário, mantém o modo por contagem de palavras (~155 wpm).
    """
    try:
        from app.services.script_sync import (
            _parse_timestamp_range_to_seconds,
            parse_picoclaw_inline_beats,
            rescale_visual_scenes_timestamps_to_total_duration,
        )

        llm_service = get_llm_service(db)
        script_body = (request_data.script or "")[:_VISUAL_SCRIPT_MAX_INPUT_CHARS].strip()
        words = script_body.split()
        wc = len(words)
        if wc == 0:
            return VisualScriptResponse(scenes=[])

        beats = parse_picoclaw_inline_beats(script_body)
        scenes: List[VisualSceneItem] = []
        last_raw = ""
        target_scenes = 0

        if len(beats) >= 2:
            beats_eff = beats[:_VISUAL_SCRIPT_MAX_TARGET_SCENES]
            N = len(beats_eff)
            target_scenes = N
            n_chunks = max(1, math.ceil(N / float(_VISUAL_SCRIPT_SCENES_PER_LLM_CALL)))
            beat_counts = _distribute_int_across_chunks(N, n_chunks)

            picoclaw_suffix = (
                "PICOCLAW / RETENÇÃO (TubeQuant): AUDIO SCRIPT has exactly TARGET_SCENE_COUNT paragraphs, each "
                "starting with `m:ss-mm:ss` from reference-video retention modeling. Output EXACTLY that many scenes in order. "
                "audio_segment = only the spoken words for that paragraph (no timestamp prefix)."
            )

            base_idx = 0
            beat_offset = 0
            for ci in range(n_chunks):
                n_beats = beat_counts[ci] if ci < len(beat_counts) else 0
                if n_beats < 1:
                    continue
                chunk_beats = beats_eff[beat_offset : beat_offset + n_beats]
                beat_offset += n_beats

                script_chunk = "\n".join(f"{tl} {body}" for tl, body in chunk_beats)
                t_c = len(chunk_beats)
                wc_c = len(script_chunk.split())
                est_min_c = wc_c / _VISUAL_SCRIPT_WPM
                est_sec_c = est_min_c * 60.0

                first_tl = chunk_beats[0][0]
                vs0, _ve = _parse_timestamp_range_to_seconds(first_tl)
                voice_time_start_sec = float(vs0)

                accept = _visual_script_chunk_accept_factory(t_c)
                part, last_raw = _run_visual_script_llm_chunk(
                    llm_service,
                    str(current_user.id),
                    script_chunk,
                    t_c,
                    wc_c,
                    est_min_c,
                    est_sec_c,
                    base_idx,
                    segment_index=ci,
                    n_segments=n_chunks,
                    voice_time_start_sec=voice_time_start_sec,
                    prompt_suffix=picoclaw_suffix,
                    picoclaw_mode=True,
                    accept_llm_result=accept,
                )
                scenes.extend(part)
                base_idx += len(part)
        else:
            target_scenes, est_min, est_sec = _visual_script_targets(wc)
            n_chunks = max(1, math.ceil(target_scenes / float(_VISUAL_SCRIPT_SCENES_PER_LLM_CALL)))
            word_counts = _distribute_int_across_chunks(wc, n_chunks)
            scene_targets = _distribute_int_across_chunks(target_scenes, n_chunks)

            base_idx = 0
            w_offset = 0
            for ci in range(n_chunks):
                wc_c = word_counts[ci] if ci < len(word_counts) else 0
                t_c = scene_targets[ci] if ci < len(scene_targets) else 0
                if wc_c < 1 or t_c < 1:
                    w_offset += wc_c
                    continue
                chunk_words = words[w_offset : w_offset + wc_c]
                w_offset += wc_c
                script_chunk = " ".join(chunk_words)
                est_min_c = wc_c / _VISUAL_SCRIPT_WPM
                est_sec_c = est_min_c * 60.0
                cum_words_before = w_offset - wc_c
                voice_time_start_sec = (cum_words_before / _VISUAL_SCRIPT_WPM) * 60.0
                accept = _visual_script_chunk_accept_factory(t_c)
                part, last_raw = _run_visual_script_llm_chunk(
                    llm_service,
                    str(current_user.id),
                    script_chunk,
                    t_c,
                    wc_c,
                    est_min_c,
                    est_sec_c,
                    base_idx,
                    segment_index=ci,
                    n_segments=n_chunks,
                    voice_time_start_sec=voice_time_start_sec,
                    accept_llm_result=accept,
                )
                scenes.extend(part)
                base_idx += len(part)

        dur_audio = request_data.narration_duration_sec
        if dur_audio is not None and float(dur_audio) > 1 and scenes:
            dumped = [s.model_dump() for s in scenes]
            resc = rescale_visual_scenes_timestamps_to_total_duration(dumped, float(dur_audio))
            scenes = [VisualSceneItem(**x) for x in resc]

        if _visual_scenes_degenerate(scenes, target_scenes):
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=(
                    "Não foi possível gerar um guia visual completo com variedade suficiente entre cenas. "
                    "Tente novamente em instantes ou ajuste o roteiro."
                ),
            )

        if not scenes and last_raw.strip():
            import logging

            logging.getLogger(__name__).warning(
                "generate_visual_script: parse devolveu 0 cenas (len_raw=%d target_scenes=%d). Início da resposta: %r",
                len(last_raw),
                target_scenes,
                last_raw[:500],
            )
        return VisualScriptResponse(scenes=scenes)
    except AllLLMProvidersFailedError:
        raise
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error generating visual script: {str(e)}",
        )


@router.post("/export-production-guide")
def export_production_guide(
    request_data: ExportProductionGuideRequest,
    current_user: User = Depends(get_current_user),
):
    """
    Gera PDF do Guia Viral de Produção (The Game do Lançamento).
    Usa dados unificados do SyncEngine (tempo | narração | B-Roll) e inclui
    seção final com Estratégia de Thumbnail (prompt + texto de impacto).
    """
    from app.services.script_sync import calculate_sync_guide, calculate_sync_guide_from_aligned_scenes
    from app.services.production_guide_pdf import build_production_guide_pdf

    clean_script = (request_data.script or "").strip()
    scenes = request_data.scenes
    visual_prompts = [s.scene_prompt_en for s in scenes]
    if not clean_script or not visual_prompts:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="script e scenes (com scene_prompt_en) são obrigatórios.",
        )
    use_aligned = all(
        (s.audio_segment or "").strip() and (s.scene_prompt_en or "").strip() for s in scenes
    )
    if use_aligned:
        sync_guide = calculate_sync_guide_from_aligned_scenes([s.model_dump() for s in scenes])
    else:
        sync_guide = calculate_sync_guide(clean_script, visual_prompts)
    pdf_bytes = build_production_guide_pdf(
        sync_guide=sync_guide,
        thumbnail_concept=request_data.thumbnail_concept or "",
        thumbnail_text=request_data.thumbnail_text or "",
        title="Guia Viral de Produção",
        subtitle="The Game do Lançamento",
        dark_mode=request_data.dark_mode or False,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=guia-viral-producao.pdf"},
    )


# Geração de thumbnail: só modelo de imagem (Nano Banana). Sem chamar LLM de texto (evita consumir cota Gemini 2.5 Flash).


def _thumbnail_quota_used_today(db: Session, user_id: str, tier: str) -> int:
    """Conta quantas gerações o usuário fez hoje no tier (standard = Imagen 4, ou pro = Nano Banana 2)."""
    from sqlalchemy import or_
    today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    q = db.query(func.count(ThumbnailHistory.id)).filter(
        ThumbnailHistory.user_id == user_id,
        ThumbnailHistory.created_at >= today_start,
    )
    if tier == "standard":
        q = q.filter(or_(ThumbnailHistory.tier_at_generation == "standard", ThumbnailHistory.tier_at_generation == "free"))
    else:
        q = q.filter(ThumbnailHistory.tier_at_generation == "pro")
    return q.scalar() or 0


# ---------------------------------------------------------------------------
# VisualContextBuilder: roteiro → elemento visual central (1 frase EN)
# ---------------------------------------------------------------------------

VISUAL_CONTEXT_PROMPT = """Analyze this video script and extract the ONE most impactful image, object, or scene that summarizes the main mystery or revelation of the content.
Reply with a single visual description in English: focus on form, color, and action. No preamble.
{niche_constraint}
Example: "A shadowy figure holding a glowing, ancient data drive."
Script:
---
{script}
---"""

FALLBACK_VISUAL_PROMPT = """Convert this video title into a short English visual description for a thumbnail (one phrase only).
Example: "O Segredo do Egito" → "Ancient Egyptian pyramid"
Title: {title}"""


def _extract_visual_context_from_script(script: str, llm_service, user_id: str, niche: Optional[str] = None) -> Optional[str]:
    """Extrai elemento visual central do roteiro via Gemini (rápido/barato). Retorna None se falhar."""
    if not script or len(script.strip()) < 50:
        return None
    niche_lower = (niche or "").lower()
    is_aviation_niche = any(kw in niche_lower for kw in ("aviation", "airplane", "aircraft", "flight", "aerospace", "avião", "aviação"))
    niche_constraint = ""
    if niche and not is_aviation_niche:
        niche_constraint = f"IMPORTANT: The video is about {niche}. The thumbnail must reflect this niche. Do NOT use airplanes, jets, propellers, or aviation imagery."
    try:
        prompt = VISUAL_CONTEXT_PROMPT.format(script=(script.strip()[:12000]), niche_constraint=niche_constraint)
        result = llm_service.generate_content(
            user_id=user_id,
            prompt=prompt,
            request_type="visual_context",
            max_tokens=150,
            temperature=0.3,
        )
        content = (result.get("content") or "").strip()
        if not content:
            return None
        first_line = content.split("\n")[0].strip()
        return first_line[:500] if first_line else None
    except Exception:
        return None


def _fallback_visual_from_title(title: str, llm_service, user_id: str) -> str:
    """Fallback: gera descrição visual simples a partir do título (ex: 'O Segredo do Egito' → 'Ancient Egyptian pyramid')."""
    if not title or not title.strip():
        return "Dramatic scene about the video topic."
    try:
        prompt = FALLBACK_VISUAL_PROMPT.format(title=title.strip()[:300])
        result = llm_service.generate_content(
            user_id=user_id,
            prompt=prompt,
            request_type="visual_context_fallback",
            max_tokens=80,
            temperature=0.2,
        )
        content = (result.get("content") or "").strip()
        first_line = content.split("\n")[0].strip() if content else ""
        return first_line[:400] if first_line else f"Dramatic scene about: {title.strip()[:200]}"
    except Exception:
        return f"Dramatic scene about: {title.strip()[:200]}"


@router.get("/generated-image/{image_id}")
def get_generated_image(
    image_id: str,
    current_user: User = Depends(get_current_user),
):
    """
    Download de imagem gerada (thumb ou cena) salva no storage (R2 ou filesystem).
    Requer autenticação; só retorna arquivos do próprio usuário.
    """
    result = get_generated_image_content(image_id, current_user.id)
    if not result:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Imagem não encontrada.")
    content, media_type = result
    return Response(
        content=content,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{image_id}"',
            "Cache-Control": "private, max-age=86400",  # 1 dia; imagem por ID não muda
        },
    )


def _execute_generate_image(db: Session, user_id: str, request_data: GenerateImageRequest) -> GenerateImageResponse:
    """
    Lógica de geração de imagem via Cloudflare. Usada pelo endpoint síncrono e pelo worker assíncrono.
    Levanta HTTPException em falha.
    """
    if not get_effective_image_provider_cloudflare_enabled(db):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Geração de imagens (TubeQuant AI) está desativada pelo Admin.",
        )
    if not (settings.cloudflare_image_worker_url or "").strip() or not (settings.cloudflare_image_worker_api_key or "").strip():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Geração de imagem via Cloudflare não configurada. "
                "Defina CLOUDFLARE_IMAGE_WORKER_URL e CLOUDFLARE_IMAGE_WORKER_API_KEY. "
                "Veja workers/cloudflare-image/README.md para deploy do worker."
            ),
        )
    try:
        data_url = generate_image_cloudflare_worker(
            request_data.prompt.strip(),
            model=request_data.model,
            aspect_ratio=request_data.aspect_ratio or "16:9",
        )
    except CloudflareWorkerError as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=e.detail[:2000],
        ) from e
    if not data_url:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Falha ao gerar imagem no Cloudflare Image Worker. Verifique a URL e a API key.",
        )
    download_url = None
    if storage_available():
        try:
            raw_bytes, ext = data_url_to_bytes(data_url)
            if request_data.normalize_to_video_frame:
                ar = (request_data.aspect_ratio or "16:9").strip().replace(" ", "")
                target = video_frame_pixel_size(request_data.video_resolution, ar)
                if target:
                    tw, th = target
                    raw_bytes, ext = normalize_scene_image_bytes_for_video(
                        raw_bytes, tw, th, extension_hint=ext
                    )
            image_id = save_generated_image(
                raw_bytes,
                user_id,
                prefix="scene",
                extension=ext,
                project_id=request_data.project_id,
            )
            if image_id:
                download_url = f"/api/llm/generated-image/{image_id}"
        except Exception:
            pass
    return GenerateImageResponse(image_url=data_url, download_url=download_url)


@router.post("/generate-image", response_model=GenerateImageResponse)
def generate_image(
    request_data: GenerateImageRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Gera imagem a partir de um prompt usando o Cloudflare Image Worker (Workers AI).
    Se GENERATED_IMAGES_STORAGE_PATH estiver configurado, salva a imagem e retorna download_url.
    """
    return _execute_generate_image(db, str(current_user.id), request_data)


def _thumbnail_visual_context_and_text(
    db: Session,
    user: User,
    request_data: ThumbnailGenerateRequest,
) -> tuple[str, str]:
    """Conceito visual + texto curto de overlay (partilhado por Motor E e Meta AI)."""
    llm_service = get_llm_service(db)
    user_id_str = str(user.id)
    title_clean = (request_data.title or "").strip()[:500]
    visual_context = (request_data.thumbnail_concept_used or "").strip()
    if not visual_context:
        if request_data.script and len((request_data.script or "").strip()) >= 50:
            niche_ctx = ((request_data.niche or "") + (f" / {request_data.subniche}" if request_data.subniche else "")).strip()
            visual_context = _extract_visual_context_from_script(
                request_data.script.strip(), llm_service, user_id_str, niche=niche_ctx.strip() or None
            ) or ""
        if not visual_context:
            visual_context = _fallback_visual_from_title(title_clean, llm_service, user_id_str)
        if not (visual_context or "").strip():
            visual_context = "Dramatic scene about the video topic."

    if request_data.thumbnail_text_hint:
        words = request_data.thumbnail_text_hint.upper().strip().split()[:4]
        thumbnail_text = " ".join(words) if words else "WATCH NOW"
    else:
        thumbnail_text = "WATCH NOW"

    return visual_context.strip(), thumbnail_text


def _execute_generate_thumbnail(db: Session, user: User, request_data: ThumbnailGenerateRequest) -> ThumbnailGenerateResponse:
    """
    Lógica de geração de thumbnail (Motor E). Usada pelo endpoint síncrono e pelo worker assíncrono.
    Levanta HTTPException ou ImageGenerationError em falha.
    """
    user_id_str = str(user.id)
    plan = (user.subscription_plan or SubscriptionPlan.STARTER.value).lower()
    raw_tier = (request_data.model_tier or "pro").lower()
    use_cloudflare = raw_tier == "cloudflare"
    use_meta_ai = raw_tier == "meta_ai"
    use_pro = not use_cloudflare and not use_meta_ai
    tier_label = "cloudflare" if use_cloudflare else ("meta_ai" if use_meta_ai else "pro")

    visual_context, thumbnail_text = _thumbnail_visual_context_and_text(db, user, request_data)

    # Etapa 1: só conceito/prompt (não gera imagem, não consome quota)
    if request_data.concept_only:
        prompt_used = build_thumbnail_prompt_free(visual_context.strip(), thumbnail_text or None)
        return ThumbnailGenerateResponse(
            image_url=None,
            prompt_used=prompt_used,
            thumbnail_text=thumbnail_text,
            thumbnail_concept_used=visual_context.strip(),
            model_used="",
            tier_at_generation=tier_label,
            quota_remaining=None,
        )

    llm_service = get_llm_service(db)

    if use_meta_ai:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Thumbnail com Meta AI só via POST /api/llm/generate-thumbnail-async com model_tier=meta_ai.",
        )

    # Etapa 2: gerar imagem
    if use_cloudflare:
        if not get_effective_image_provider_cloudflare_enabled(db):
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Geração de imagens (TubeQuant AI) está desativada pelo Admin.",
            )
        if not (settings.cloudflare_image_worker_url or "").strip() or not (settings.cloudflare_image_worker_api_key or "").strip():
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Geração com Cloudflare não configurada. Defina CLOUDFLARE_IMAGE_WORKER_URL e CLOUDFLARE_IMAGE_WORKER_API_KEY.",
            )
        # Gera cena SEM texto no prompt; o texto é carimbado depois com PIL (evita duplicar/sobrepor)
        prompt_no_text = build_thumbnail_prompt_free(visual_context.strip(), None)
        try:
            data_url = generate_image_cloudflare_worker(
                prompt_no_text,
                model=request_data.model,
                aspect_ratio=request_data.aspect_ratio or "16:9",
            )
        except CloudflareWorkerError as e:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=e.detail[:2000],
            ) from e
        if not data_url:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Falha ao gerar imagem no Cloudflare Worker.",
            )
        groq_key = llm_service.get_user_groq_api_key(user_id_str)
        quality_guard = ThumbnailQualityGuardService(groq_key)
        try:
            image_url, thumbnail_audit = quality_guard.run(
                data_url,
                thumbnail_text,
                niche=request_data.niche,
                archetype="",
                emotion="",
            )
        except Exception:
            try:
                image_url = apply_text_overlay_safe_zone(
                    data_url, thumbnail_text, position_mode="bottom_center"
                )
            except ImageGenerationError:
                image_url = data_url
            thumbnail_audit = None
        prompt_used = f"{prompt_no_text}\n\nTypography overlay (Python): \"{thumbnail_text}\""
        model_label = "TubeQuant AI"
        download_url = None
        if storage_available():
            try:
                raw_bytes, ext = data_url_to_bytes(image_url)
                image_id = save_generated_image(
                    raw_bytes,
                    user.id,
                    prefix="thumb",
                    extension=ext,
                    project_id=request_data.project_id,
                )
                if image_id:
                    image_url = f"/api/llm/generated-image/{image_id}"
                    download_url = image_url
            except Exception:
                pass
        record = ThumbnailHistory(
            user_id=user.id,
            project_id=request_data.project_id,
            image_url=download_url or image_url,
            model_used=model_label,
            real_model_used=None,
            prompt_text=prompt_used,
            ctr_score=None,
            tier_at_generation=tier_label,
        )
        db.add(record)
        db.commit()
        return ThumbnailGenerateResponse(
            image_url=image_url,
            download_url=download_url,
            prompt_used=prompt_used,
            thumbnail_text=thumbnail_text,
            thumbnail_concept_used=visual_context.strip(),
            model_used=model_label,
            tier_at_generation=tier_label,
            quota_remaining=None,
            thumbnail_audit=thumbnail_audit,
        )
    if not use_pro:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"model_tier inválido: {raw_tier!r}. Use pro, cloudflare ou meta_ai.",
        )
    if not get_effective_image_provider_gemini_enabled(db):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Geração de imagens (Gemini Pro) está desativada pelo Admin.",
        )
    gemini_key = llm_service.get_user_gemini_api_key(user_id_str)
    if not gemini_key:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Configure o Gemini nas configurações de LLM (sua API key) para gerar thumbnails.",
        )
    if use_pro:
        if plan not in THUMBNAIL_PRO_PLANS:
            raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED,
                detail="Gemini Pro requer assinatura Creator, Pro ou Ultra. Faça upgrade para desbloquear.",
            )
        used_today = _thumbnail_quota_used_today(db, user_id_str, "pro")
        if used_today >= THUMBNAIL_QUOTA_PRO_PER_DAY:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Limite diário do Gemini Pro atingido ({THUMBNAIL_QUOTA_PRO_PER_DAY}/dia). Tente amanhã ou use TubeQuant AI.",
            )
        quota_limit = THUMBNAIL_QUOTA_PRO_PER_DAY
    force_python_overlay = request_data.force_python_overlay is True or bool(thumbnail_text and thumbnail_text != "WATCH NOW")
    image_url, model_label, prompt_used = generate_thumbnail_image(
        visual_context.strip(),
        api_key=gemini_key,
        aspect_ratio="16:9",
        tier="pro",
        text_overlay=thumbnail_text,
        force_python_overlay=force_python_overlay,
    )
    raw_data_url = image_url  # imagem sem overlay Python (para Quality Guard auto-fix)
    thumbnail_audit = None
    groq_key = llm_service.get_user_groq_api_key(user_id_str)
    if force_python_overlay:
        # Overlay veio do modelo; só auditar (sem raw para auto-fix).
        if groq_key and thumbnail_text and image_url and image_url.startswith("data:"):
            try:
                # Overlay veio do modelo; não há imagem bruta para auto-fix, só auditoria.
                auditor = ThumbnailAuditorService(groq_key)
                thumbnail_audit = auditor.audit(
                    image_url,
                    niche=request_data.niche,
                    archetype="",
                    expected_overlay=thumbnail_text,
                    emotion="",
                )
            except Exception:
                thumbnail_audit = None
    else:
        # Overlay em Python: Quality Guard orquestra overlay + auditoria + auto-fix.
        quality_guard = ThumbnailQualityGuardService(groq_key)
        try:
            image_url, thumbnail_audit = quality_guard.run(
                raw_data_url,
                thumbnail_text,
                niche=request_data.niche,
                archetype="",
                emotion="",
            )
        except Exception:
            try:
                image_url = apply_text_overlay_safe_zone(
                    raw_data_url, thumbnail_text, position_mode="bottom_center"
                )
            except ImageGenerationError:
                pass

    # Salvar no storage se configurado (usuário pode baixar depois)
    download_url = None
    if storage_available() and image_url and image_url.startswith("data:"):
        try:
            raw_bytes, ext = data_url_to_bytes(image_url)
            image_id = save_generated_image(
                raw_bytes,
                user.id,
                prefix="thumb",
                extension=ext,
                project_id=request_data.project_id,
            )
            if image_id:
                download_url = f"/api/llm/generated-image/{image_id}"
        except Exception:
            pass

    real_model_used = "Nano Banana 2" if "Fallback" in (model_label or "") else None
    record = ThumbnailHistory(
        user_id=user.id,
        project_id=request_data.project_id,
        image_url=download_url or image_url,
        model_used=model_label,
        real_model_used=real_model_used,
        prompt_text=prompt_used,
        ctr_score=None,
        tier_at_generation=tier_label,
    )
    db.add(record)
    db.commit()

    quota_remaining = quota_limit - (used_today + 1)

    return ThumbnailGenerateResponse(
        image_url=image_url,
        download_url=download_url,
        prompt_used=prompt_used,
        thumbnail_text=thumbnail_text,
        thumbnail_concept_used=visual_context.strip(),
        model_used=model_label,
        tier_at_generation=tier_label,
        quota_remaining=quota_remaining,
        thumbnail_audit=thumbnail_audit,
    )


@router.post("/generate-thumbnail", response_model=ThumbnailGenerateResponse)
def generate_thumbnail(
    request_data: ThumbnailGenerateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    _: None = Depends(rate_limit_generation),
):
    """
    Motor E: apenas Gemini Pro e TubeQuant AI. Salva no histórico qual motor foi usado.
    """
    try:
        return _execute_generate_thumbnail(db, current_user, request_data)
    except HTTPException:
        raise
    except ImageGenerationError as e:
        msg = e.message or ""
        if "429" in msg or "ClientError" in msg or "rate limit" in msg.lower() or "quota" in msg.lower() or "resource_exhausted" in msg.lower():
            detail = (
                "O motor de imagem está superaquecido! Tente novamente em 30 segundos "
                "ou verifique sua cota na Google AI Studio."
            )
            status_code = status.HTTP_429_TOO_MANY_REQUESTS
        elif "Configure o Gemini" in msg:
            detail = msg
            status_code = status.HTTP_400_BAD_REQUEST
        else:
            detail = msg
            status_code = status.HTTP_502_BAD_GATEWAY
        raise HTTPException(status_code=status_code, detail=detail)
    except Exception as e:
        err_str = str(e)
        if "429" in err_str or "rate limit" in err_str.lower() or "quota" in err_str.lower():
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="O motor de imagem está superaquecido! Tente novamente em 30 segundos ou verifique sua cota na Google AI Studio.",
            )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao gerar thumbnail: {str(e)}",
        )


def _run_pivot_background(task_id: str, user_id: str, request_data_dict: Dict[str, Any]) -> None:
    """Worker em background para Refinar Estratégia (pivot). Mesmo fluxo do thumbnail async: Groq + Cloudflare + overlay."""
    db = SessionLocal()
    try:
        task_uuid = uuid.UUID(task_id)
        task = db.query(ImageGenerationTask).filter(
            ImageGenerationTask.id == task_uuid,
            ImageGenerationTask.user_id == user_id,
        ).first()
        if not task:
            return
        user = db.query(User).filter(User.id == uuid.UUID(user_id)).first()
        if not user:
            task.status = "failed"
            task.error_message = "Usuário não encontrado."
            db.commit()
            return
        task.status = "processing"
        task.progress = 5
        task.current_step = "Analisando thumbnail atual..."
        db.commit()

        request_data = ThumbnailPivotRequest(**request_data_dict)
        image_data_url = None
        if request_data.current_image_url:
            image_data_url = _thumbnail_pivot_image_to_data_url(request_data.current_image_url, user.id)
        if not image_data_url:
            task.status = "failed"
            task.error_message = "Imagem atual não encontrada no storage."
            db.commit()
            return

        task.progress = 15
        task.current_step = "Gerando novo conceito com IA..."
        db.commit()

        llm_service = get_llm_service(db)
        groq_key = llm_service.get_user_groq_api_key(str(user.id))
        if not groq_key:
            task.status = "failed"
            task.error_message = "Configure a chave Groq nas configurações de LLM."
            db.commit()
            return

        pivot = ThumbnailPivotService(groq_key)
        out = pivot.run(
            image_data_url,
            request_data.feedback.strip(),
            (request_data.overlay_text or "").strip() or "WATCH NOW",
            niche=request_data.niche,
            archetype=request_data.archetype or "",
            aspect_ratio="16:9",
        )

        task.progress = 90
        task.current_step = "Salvando..."
        db.commit()

        image_url = out["image_url"]
        download_url = None
        if storage_available() and image_url and image_url.startswith("data:"):
            try:
                raw_bytes, ext = data_url_to_bytes(image_url)
                image_id = save_generated_image(
                    raw_bytes,
                    user.id,
                    prefix="thumb",
                    extension=ext,
                    project_id=request_data.project_id,
                )
                if image_id:
                    path_url = f"/api/llm/generated-image/{image_id}"
                    download_url = path_url
                    image_url = path_url
            except Exception:
                pass
        record = ThumbnailHistory(
            user_id=user.id,
            project_id=request_data.project_id,
            image_url=download_url or image_url,
            model_used=out["model_used"],
            real_model_used=None,
            prompt_text=out["prompt_used"],
            ctr_score=None,
            tier_at_generation=out["tier_at_generation"],
        )
        db.add(record)
        db.commit()

        task.status = "completed"
        task.progress = 100
        task.current_step = "Concluído"
        task.result_image_url = download_url or image_url
        task.result_download_url = download_url
        task.result_metadata = {
            "prompt_used": out["prompt_used"],
            "thumbnail_text": out["thumbnail_text"],
            "thumbnail_concept_used": out["thumbnail_concept_used"],
            "model_used": out["model_used"],
            "tier_at_generation": out["tier_at_generation"],
            "thumbnail_audit": out.get("thumbnail_audit"),
        }
        db.commit()
    except Exception as e:
        import logging
        logging.getLogger(__name__).exception("pivot background failed: %s", e)
        task = db.query(ImageGenerationTask).filter(ImageGenerationTask.id == uuid.UUID(task_id)).first()
        if task:
            task.status = "failed"
            task.error_message = str(e)[:2000]
            db.commit()
    finally:
        db.close()


def _thumbnail_pivot_image_to_data_url(current_image_url: str, user_id: int) -> Optional[str]:
    """Extrai image_id de URL do nosso storage e retorna data URL (base64) ou None."""
    if not current_image_url or "generated-image/" not in current_image_url:
        return None
    raw = current_image_url.split("generated-image/")[-1].split("?")[0].strip("/")
    if not raw:
        return None
    result = get_generated_image_content(raw, user_id)
    if not result:
        import logging
        logging.getLogger(__name__).warning("thumbnail-pivot: image not found in storage id=%r user_id=%s", raw, user_id)
        return None
    import base64
    bytes_data, media_type = result
    b64 = base64.standard_b64encode(bytes_data).decode("ascii")
    return f"data:{media_type};base64,{b64}"


@router.post("/thumbnail-pivot", response_model=ThumbnailGenerateResponse)
def thumbnail_pivot(
    request_data: ThumbnailPivotRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    _: None = Depends(rate_limit_generation),
):
    """
    Regeneração Estratégica: Groq analisa a thumb atual + feedback, sugere novo prompt,
    gera nova imagem no Cloudflare e aplica ThumbnailQualityGuard (overlay + auditoria + auto-fix).
    Requer Groq BYOK e Cloudflare configurado.
    """
    if not (settings.cloudflare_image_worker_url or "").strip() or not (settings.cloudflare_image_worker_api_key or "").strip():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Regeneração Estratégica exige Cloudflare configurado (CLOUDFLARE_IMAGE_WORKER_*).",
        )
    llm_service = get_llm_service(db)
    groq_key = llm_service.get_user_groq_api_key(str(current_user.id))
    if not groq_key:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Configure a chave Groq nas configurações de LLM para usar Regeneração Estratégica.",
        )
    image_data_url = None
    if request_data.current_image_url:
        image_data_url = _thumbnail_pivot_image_to_data_url(request_data.current_image_url, current_user.id)
    if not image_data_url:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Envie a URL da thumbnail atual (current_image_url) para a IA analisar e sugerir mudanças.",
        )
    overlay_text = (request_data.overlay_text or "").strip() or "WATCH NOW"
    import time as _time
    _t0 = _time.monotonic()
    try:
        pivot = ThumbnailPivotService(groq_key)
        out = pivot.run(
            image_data_url,
            request_data.feedback.strip(),
            overlay_text,
            niche=request_data.niche,
            archetype=request_data.archetype or "",
            aspect_ratio="16:9",
        )
    except Exception as e:
        import logging
        log = logging.getLogger(__name__)
        log.exception("thumbnail-pivot failed: %s", e)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Falha na Regeneração Estratégica: {str(e)}",
        )
    _elapsed = _time.monotonic() - _t0
    import logging
    logging.getLogger(__name__).info("thumbnail-pivot completed in %.1fs (Groq + Cloudflare + overlay)", _elapsed)
    image_url = out["image_url"]
    data_url_for_preview = image_url if (image_url and image_url.startswith("data:")) else None
    download_url = None
    if storage_available() and image_url and image_url.startswith("data:"):
        try:
            raw_bytes, ext = data_url_to_bytes(image_url)
            image_id = save_generated_image(
                raw_bytes,
                current_user.id,
                prefix="thumb",
                extension=ext,
                project_id=request_data.project_id,
            )
            if image_id:
                path_url = f"/api/llm/generated-image/{image_id}"
                download_url = path_url
                image_url = path_url
        except Exception:
            pass
    record = ThumbnailHistory(
        user_id=current_user.id,
        project_id=request_data.project_id,
        image_url=download_url or image_url,
        model_used=out["model_used"],
        real_model_used=None,
        prompt_text=out["prompt_used"],
        ctr_score=None,
        tier_at_generation=out["tier_at_generation"],
    )
    db.add(record)
    db.commit()
    return ThumbnailGenerateResponse(
        image_url=data_url_for_preview or image_url,
        download_url=download_url,
        prompt_used=out["prompt_used"],
        thumbnail_text=out["thumbnail_text"],
        thumbnail_concept_used=out["thumbnail_concept_used"],
        model_used=out["model_used"],
        tier_at_generation=out["tier_at_generation"],
        quota_remaining=None,
        thumbnail_audit=out.get("thumbnail_audit"),
    )


@router.post("/thumbnail-pivot-async", response_model=GenerateThumbnailAsyncResponse)
def thumbnail_pivot_async(
    request_data: ThumbnailPivotRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    _: None = Depends(rate_limit_generation),
):
    """
    Refinar Estratégia em background (igual ao Gerar Viral). Retorna task_id para polling em GET /api/llm/image-task-status/{task_id}.
    """
    if not (settings.cloudflare_image_worker_url or "").strip() or not (settings.cloudflare_image_worker_api_key or "").strip():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Regeneração Estratégica exige Cloudflare configurado (CLOUDFLARE_IMAGE_WORKER_*).",
        )
    llm_service = get_llm_service(db)
    groq_key = llm_service.get_user_groq_api_key(str(current_user.id))
    if not groq_key:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Configure a chave Groq nas configurações de LLM para usar Regeneração Estratégica.",
        )
    if not request_data.current_image_url:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Envie a URL da thumbnail atual (current_image_url) para a IA analisar e sugerir mudanças.",
        )
    image_data_url = _thumbnail_pivot_image_to_data_url(request_data.current_image_url, current_user.id)
    if not image_data_url:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Imagem atual não encontrada. Use uma thumbnail gerada por este projeto.",
        )
    task = ImageGenerationTask(
        user_id=current_user.id,
        task_type="thumbnail",
        status="pending",
        progress=0,
        current_step="Na fila (Refinar Estratégia)...",
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    payload = request_data.model_dump()
    background_tasks.add_task(_run_pivot_background, str(task.id), str(current_user.id), payload)
    return GenerateThumbnailAsyncResponse(
        task_id=str(task.id),
        status_url=f"/api/llm/image-task-status/{task.id}",
    )


def _run_thumbnail_background(task_id: str, user_id: str, request_data_dict: Dict[str, Any]) -> None:
    """Worker em background para geração de thumbnail. Atualiza ImageGenerationTask com resultado ou erro."""
    db = SessionLocal()
    try:
        task_uuid = uuid.UUID(task_id)
        uid = uuid.UUID(user_id) if isinstance(user_id, str) else user_id
        task = db.query(ImageGenerationTask).filter(
            ImageGenerationTask.id == task_uuid,
            ImageGenerationTask.user_id == uid,
        ).first()
        if not task:
            return
        user = db.query(User).filter(User.id == uid).first()
        if not user:
            task.status = "failed"
            task.error_message = "Usuário não encontrado."
            db.commit()
            return
        task.status = "processing"
        task.progress = 10
        task.current_step = "Gerando thumbnail..."
        db.commit()

        request_data = ThumbnailGenerateRequest(**request_data_dict)
        if (request_data.model_tier or "").lower() == "meta_ai":
            from app.integrations.meta_ai_playwright.celery_worker import meta_ai_generate_image_task
            from app.integrations.meta_ai_playwright.factory import get_meta_ai_generation_port

            port = get_meta_ai_generation_port(db=db)
            if not port.disponivel():
                task.status = "failed"
                task.error_message = (
                    "Meta AI não está disponível. Confirme o Admin, META_AI_STORAGE_STATE_PATH "
                    "e o worker da fila meta_ai (ver docs/META_AI_PLAYWRIGHT_PROVIDER.md)."
                )
                db.commit()
                return

            visual_context, thumbnail_text = _thumbnail_visual_context_and_text(db, user, request_data)
            prompt_no_text = build_thumbnail_prompt_free(visual_context.strip(), None)
            prompt_used = f"{prompt_no_text}\n\nTypography overlay (Python): \"{thumbnail_text}\""
            # Overlay no worker via JSON na tarefa (evita kwargs novos no Celery = workers antigos).
            task.result_metadata = {
                "_meta_thumb_overlay": thumbnail_text,
                "_meta_thumb_extras": {
                    "prompt_used": prompt_used,
                    "thumbnail_text": thumbnail_text,
                    "thumbnail_concept_used": visual_context.strip(),
                    "model_used": "Meta AI",
                    "tier_at_generation": "meta_ai",
                    "niche": (request_data.niche or "").strip() or None,
                },
            }
            db.commit()
            meta_ai_generate_image_task.delay(
                prompt=prompt_no_text,
                user_id=str(user.id),
                aspect_ratio=request_data.aspect_ratio,
                project_id=request_data.project_id,
                timeout_s=480.0,
                reference_paths=None,
                kit_image_task_id=str(task.id),
            )
            task.current_step = "Na fila Meta AI (Playwright)…"
            task.progress = 5
            db.commit()
            return

        result = _execute_generate_thumbnail(db, user, request_data)

        task.status = "completed"
        task.progress = 100
        task.current_step = "Concluído"
        task.result_image_url = result.image_url
        task.result_download_url = result.download_url
        task.result_metadata = {
            "prompt_used": result.prompt_used,
            "thumbnail_text": result.thumbnail_text,
            "thumbnail_concept_used": result.thumbnail_concept_used,
            "model_used": result.model_used,
            "tier_at_generation": result.tier_at_generation,
            "thumbnail_audit": result.thumbnail_audit,
        }
        db.commit()
    except HTTPException as e:
        task = db.query(ImageGenerationTask).filter(ImageGenerationTask.id == uuid.UUID(task_id)).first()
        if task:
            task.status = "failed"
            task.error_message = (e.detail if isinstance(e.detail, str) else str(e.detail))[:2000]
            db.commit()
    except Exception as e:
        task = db.query(ImageGenerationTask).filter(ImageGenerationTask.id == uuid.UUID(task_id)).first()
        if task:
            task.status = "failed"
            task.error_message = str(e)[:2000]
            db.commit()
    finally:
        db.close()


@router.post("/generate-thumbnail-async", response_model=GenerateThumbnailAsyncResponse)
def generate_thumbnail_async(
    request_data: ThumbnailGenerateRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    _: None = Depends(rate_limit_generation),
):
    """
    Dispara geração de thumbnail em background. Retorna task_id para polling em GET /api/llm/image-task-status/{task_id}.
    """
    if request_data.concept_only:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="generate-thumbnail-async não suporta concept_only. Use o endpoint síncrono /generate-thumbnail para só conceito.",
        )
    task = ImageGenerationTask(
        user_id=current_user.id,
        task_type="thumbnail",
        status="pending",
        progress=0,
        current_step="Na fila...",
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    payload = request_data.model_dump()
    background_tasks.add_task(
        _run_thumbnail_background,
        str(task.id),
        str(current_user.id),
        payload,
    )
    return GenerateThumbnailAsyncResponse(
        task_id=str(task.id),
        status_url=f"/api/llm/image-task-status/{task.id}",
    )


@router.get("/image-task-status/{task_id}", response_model=ImageTaskStatusResponse)
def get_image_task_status(
    task_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retorna status da tarefa de geração de imagem (thumbnail ou image)."""
    try:
        task_uuid = uuid.UUID(task_id)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="task_id inválido.")
    task = db.query(ImageGenerationTask).filter(
        ImageGenerationTask.id == task_uuid,
        ImageGenerationTask.user_id == current_user.id,
    ).first()
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tarefa não encontrada.")
    return ImageTaskStatusResponse(
        task_id=str(task.id),
        task_type=task.task_type,
        status=task.status,
        progress=task.progress or 0,
        current_step=task.current_step,
        result_image_url=task.result_image_url,
        result_download_url=task.result_download_url,
        result_metadata=task.result_metadata,
        error_message=task.error_message,
    )


def _run_image_background(task_id: str, user_id: str, request_data_dict: Dict[str, Any]) -> None:
    """Worker em background para geração de imagem (cena) via Cloudflare. Atualiza ImageGenerationTask."""
    db = SessionLocal()
    try:
        task_uuid = uuid.UUID(task_id)
        task = db.query(ImageGenerationTask).filter(
            ImageGenerationTask.id == task_uuid,
            ImageGenerationTask.user_id == user_id,
        ).first()
        if not task:
            return
        task.status = "processing"
        task.progress = 20
        task.current_step = "Gerando imagem..."
        db.commit()

        request_data = GenerateImageRequest(**request_data_dict)
        result = _execute_generate_image(db, user_id, request_data)

        task.status = "completed"
        task.progress = 100
        task.current_step = "Concluído"
        task.result_image_url = result.image_url
        task.result_download_url = result.download_url
        task.result_metadata = {}
        db.commit()
    except HTTPException as e:
        task = db.query(ImageGenerationTask).filter(ImageGenerationTask.id == uuid.UUID(task_id)).first()
        if task:
            task.status = "failed"
            task.error_message = (e.detail if isinstance(e.detail, str) else str(e.detail))[:2000]
            db.commit()
    except Exception as e:
        task = db.query(ImageGenerationTask).filter(ImageGenerationTask.id == uuid.UUID(task_id)).first()
        if task:
            task.status = "failed"
            task.error_message = str(e)[:2000]
            db.commit()
    finally:
        db.close()


@router.post("/generate-image-async", response_model=GenerateImageAsyncResponse)
def generate_image_async(
    request_data: GenerateImageRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Dispara geração de imagem (cena) em background via Cloudflare. Retorna task_id para polling em GET /api/llm/image-task-status/{task_id}.
    """
    task = ImageGenerationTask(
        user_id=current_user.id,
        task_type="image",
        status="pending",
        progress=0,
        current_step="Na fila...",
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    payload = request_data.model_dump()
    background_tasks.add_task(
        _run_image_background,
        str(task.id),
        str(current_user.id),
        payload,
    )
    return GenerateImageAsyncResponse(
        task_id=str(task.id),
        status_url=f"/api/llm/image-task-status/{task.id}",
    )


@router.get("/thumbnail-quota")
def get_thumbnail_quota(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retorna quota do Gemini Pro (100/dia). TubeQuant AI não tem cota no endpoint."""
    user_id_str = str(current_user.id)
    pro_used = _thumbnail_quota_used_today(db, user_id_str, "pro")
    plan = (current_user.subscription_plan or SubscriptionPlan.STARTER.value).lower()
    can_use_pro = plan in THUMBNAIL_PRO_PLANS
    llm_service = get_llm_service(db)
    has_gemini_key = bool(llm_service.get_user_gemini_api_key(user_id_str))
    gemini_enabled = get_effective_image_provider_gemini_enabled(db)
    return {
        "free": {"used": 0, "limit": 0, "remaining": 0},
        "pro": {
            "used": pro_used,
            "limit": THUMBNAIL_QUOTA_PRO_PER_DAY,
            "remaining": THUMBNAIL_QUOTA_PRO_PER_DAY - pro_used,
            "available": gemini_enabled and can_use_pro and has_gemini_key,
        },
    }


@router.get("/image-providers")
def get_image_providers(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Disponibilidade de provedores de imagem para UI (Kit Viral)."""
    from app.api.meta_ai_kit import _meta_ai_kit_availability_payload

    user_id_str = str(current_user.id)
    llm_service = get_llm_service(db)
    has_gemini_key = bool(llm_service.get_user_gemini_api_key(user_id_str))
    plan = (current_user.subscription_plan or SubscriptionPlan.STARTER.value).lower()
    can_use_pro = plan in THUMBNAIL_PRO_PLANS
    gemini_enabled = get_effective_image_provider_gemini_enabled(db)
    cloudflare_enabled = get_effective_image_provider_cloudflare_enabled(db)
    meta = _meta_ai_kit_availability_payload(db)
    return {
        "cloudflare": {"enabled": cloudflare_enabled},
        "pro": {"enabled": gemini_enabled, "available": gemini_enabled and can_use_pro and has_gemini_key},
        "meta_ai": {"enabled": bool(meta.feature_enabled), "available": bool(meta.available), "erro_codigo": meta.erro_codigo},
    }


@router.get("/thumbnail-history")
def get_thumbnail_history(
    project_id: Optional[str] = Query(None, description="Filtrar por project_id (ex: content_plan_id)"),
    limit: int = Query(20, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Lista histórico de thumbnails do usuário (Galeria de Versões)."""
    q = db.query(ThumbnailHistory).filter(ThumbnailHistory.user_id == current_user.id)
    if project_id:
        q = q.filter(ThumbnailHistory.project_id == project_id)
    rows = q.order_by(ThumbnailHistory.created_at.desc()).limit(limit).all()
    return {
        "items": [
            {
                "id": str(r.id),
                "image_url": r.image_url,
                "model_used": r.model_used,
                "prompt_text": r.prompt_text[:200] + "..." if len(r.prompt_text or "") > 200 else (r.prompt_text or ""),
                "ctr_score": r.ctr_score,
                "tier_at_generation": r.tier_at_generation,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ],
    }


@router.delete("/thumbnail-history/{history_id}")
def delete_thumbnail_from_history(
    history_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Remove um item da Galeria de Versões (só do histórico; arquivo no storage permanece)."""
    try:
        uid = uuid.UUID(history_id)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="ID inválido")
    row = db.query(ThumbnailHistory).filter(
        ThumbnailHistory.id == uid,
        ThumbnailHistory.user_id == current_user.id,
    ).first()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Thumbnail não encontrada")
    db.delete(row)
    db.commit()
    return {"ok": True, "id": history_id}


# Palavras proibidas no texto de overlay (modo corporativo). Se a IA retornar alguma, forçar retry.
EXTRACT_THUMB_FORBIDDEN_WORDS = (
    "indústria", "industria", "economize", "milhares", "eficiência", "eficiencia",
    "gestão", "gestao", "fornecedor", "monitoramento total", "melhores práticas",
)

EXTRACT_THUMB_TEXT_SYSTEM = """You are an aggressive YouTube thumbnail copywriter. Given a video script, extract a PUNCH overlay text (2-3 words max) for the thumbnail. NEVER use corporate or formal language.

CRITICAL — YOU MUST OUTPUT EXACTLY 3 OPTIONS. The "options" array must have exactly 3 strings, no more, no less:
1) THE QUESTION: A short question that points to a failure or pain. Examples (PT): "SISTEMA LENTO?", "CEGO NO ERRO?". Examples (EN): "BROKE FOR GOOD?", "BLIND TO BUGS?".
2) THE RELIEF: The "magic solution" / relief. Examples (PT): "ADEUS CAOS", "SOLUÇÃO FINAL". Examples (EN): "DEBT FREE NOW", "FINAL FIX".
3) THE SECRET: "Insider info" — what they don't tell you. Examples (PT): "O SEGREDO", "NÃO TE CONTAM". Examples (EN): "THEY HIDE THIS", "THE REAL TRICK".

RULES:
- Max 2-3 words per option. Short, visceral, CAPS.
- FORBIDDEN WORDS (never use): Indústria, Economize, Milhares, Eficiência, Gestão, Fornecedor, "melhores práticas", "monitoramento total". If you use any of these, the output is invalid.
- options: Array of EXACTLY 3 strings: [QUESTION, RELIEF, SECRET]. Example: ["SISTEMA CEGO?", "ADEUS CAOS", "NÃO TE CONTAM"].

Output format (JSON only, no markdown):
- thumb_overlay_text: Your main suggestion in CAPS (2-3 words). Pick the strongest of the 3 angles.
- why: One short phrase in the SAME language as the script (Portuguese if script is PT, English if script is EN).
- options: Exactly 3 alternatives in CAPS, same language as the script: [question, relief, secret].

Output ONLY: {"thumb_overlay_text": "...", "why": "...", "options": ["...", "...", "..."]}."""

# Motor G: CTR Predictor — análise visual da thumbnail + título (Gemini Vision)
CTR_PREDICT_SYSTEM = """Você é um especialista em CTR e thumbnails para YouTube. Analise a imagem (thumbnail) e o título do vídeo.

Critérios de avaliação (nota final 0-100):
1) CONTRASTE (peso 30%): O texto na imagem está legível? Cores destacam do fundo? Bom para mobile?
2) CURIOSIDADE (peso 40%): A imagem cria uma pergunta ou desejo de clicar? Gancho visual forte?
3) RELEVÂNCIA (peso 30%): A imagem combina com o título? Mensagem alinhada?

Responda APENAS com um JSON válido, sem markdown, sem texto extra:
{
  "score": <número 0-100>,
  "strengths": ["ponto forte 1", "ponto forte 2"],
  "suggestion": "Uma frase curta de ajuste sugerido (ex: Aumente o texto para mobile)",
  "tips": ["dica 1", "dica 2", "dica 3"]
}
Seja direto e prático. strengths e tips em português do Brasil."""


def _parse_extract_thumb_json(content: str) -> dict:
    raw = (content or "").strip()
    if "```" in raw:
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```\s*$", "", raw)
    raw = raw.strip()
    try:
        return json.loads(raw) if raw else {}
    except json.JSONDecodeError:
        return {}


def _contains_forbidden_thumb_word(text: str) -> bool:
    """Retorna True se o texto contiver alguma palavra da lista anti-corporativa."""
    if not text or not isinstance(text, str):
        return False
    lower = text.lower().strip()
    return any(word in lower for word in EXTRACT_THUMB_FORBIDDEN_WORDS)


def _parse_ctr_predict_json(content: str) -> dict:
    """Extrai score, strengths, suggestion, tips do JSON retornado pelo Gemini Vision."""
    raw = (content or "").strip()
    if "```" in raw:
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```\s*$", "", raw)
    raw = raw.strip()
    try:
        return json.loads(raw) if raw else {}
    except json.JSONDecodeError:
        return {}


def _script_looks_english(script: str) -> bool:
    """Heuristic: script is mostly ASCII and has common English words."""
    if not script or len(script) < 100:
        return False
    sample = script[:2000].lower()
    try:
        sample.encode("ascii")
    except UnicodeEncodeError:
        return False
    en_markers = (" the ", " and ", " you ", " your ", " that ", " this ", " with ", " for ", " are ", " was ")
    return sum(1 for m in en_markers if m in sample) >= 2


def _build_extract_thumb_prompt(
    script: str,
    more_urgency: bool = False,
    is_retry: bool = False,
    language: Optional[str] = None,
) -> str:
    extra = ""
    if more_urgency or is_retry:
        extra = "\n\nCRITICAL: Generate with MORE URGENCY and LESS formality. No corporate tone. If this is a retry, do NOT use: Indústria, Economize, Milhares, Eficiência, Gestão, Fornecedor. Use punchy, visceral phrases only."
    use_english = (
        (language and (language.lower().startswith("en") or language.upper() == "EN"))
        or (not language and _script_looks_english(script))
    )
    lang_instruction = ""
    lang = (language or "").strip().lower()
    wants_romanized = (
        lang.startswith("hi")
        or lang.startswith("hindi")
        or lang.startswith("ur")
        or lang.startswith("urdu")
        or lang.startswith("ja")
        or lang.startswith("japanese")
        or lang.startswith("zh")
        or lang.startswith("chinese")
        or lang.startswith("ko")
        or lang.startswith("korean")
    )
    if wants_romanized:
        lang_instruction = """

CRITICAL — SCRIPT LANGUAGE: You MUST write the overlay text using LATIN characters only (romanization).
FORBIDDEN: Devanagari (e.g. कैसे), Arabic/Urdu script (e.g. کیسے), Japanese kana/kanji, Chinese Han characters, Korean Hangul.
All fields (thumb_overlay_text, why, options) must be romanized in Latin script (e.g. Romaji / Pinyin / Hinglish). Do NOT output English translations."""
    elif use_english:
        lang_instruction = """

CRITICAL — SCRIPT LANGUAGE: The script is in ENGLISH. You MUST output thumb_overlay_text, why, and ALL 3 options in ENGLISH only. Never use Portuguese. Examples: question = "BROKE FOR GOOD?", relief = "DEBT FREE NOW", secret = "THEY HIDE THIS". The "why" field must also be in English (e.g. "Triggers fear of not knowing what's happening")."""
    else:
        lang_instruction = """

IMPORTANT — SCRIPT LANGUAGE: The script is in PORTUGUESE. Output thumb_overlay_text, why, and ALL 3 options in Portuguese only. Examples: "SISTEMA LENTO?", "ADEUS CAOS", "NÃO TE CONTAM"."""
    return f"""{EXTRACT_THUMB_TEXT_SYSTEM}{extra}{lang_instruction}

SCRIPT:
---
{script[:8000]}
---

JSON:"""


@router.post("/extract-thumbnail-text", response_model=ExtractThumbnailTextResponse)
def extract_thumbnail_text(
    request_data: ExtractThumbnailTextRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Extrai do roteiro as 3 palavras mais impactantes para overlay na thumbnail,
    com justificativa e 3 opções: Pergunta (falha), Alívio (solução), Segredo (insider).
    Filtro anti-corporativo: palavras proibidas geram retry automático.
    """
    try:
        llm_service = get_llm_service(db)
        script = request_data.script[:8000]
        more_urgency = getattr(request_data, "more_urgency", False) or False
        language = getattr(request_data, "language", None) or None
        lang = (language or "").strip().lower()
        wants_romanized = (
            lang.startswith("hi")
            or lang.startswith("hindi")
            or lang.startswith("ur")
            or lang.startswith("urdu")
            or lang.startswith("ja")
            or lang.startswith("japanese")
            or lang.startswith("zh")
            or lang.startswith("chinese")
            or lang.startswith("ko")
            or lang.startswith("korean")
        )
        forbidden_script_re = re.compile(r"[\u0900-\u097F\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\u3040-\u309F\u30A0-\u30FF\u3400-\u4DBF\u4E00-\u9FFF\uAC00-\uD7AF]")

        for attempt in range(2):
            is_retry = attempt == 1
            prompt = _build_extract_thumb_prompt(script, more_urgency=more_urgency, is_retry=is_retry, language=language)

            result = llm_service.generate_content(
                user_id=str(current_user.id),
                prompt=prompt,
                request_type="script_generation",
                max_tokens=400,
                temperature=0.4 if not is_retry else 0.6,
            )
            raw = (result.get("content") or "").strip()
            if wants_romanized and forbidden_script_re.search(raw or ""):
                # Force retry when the model outputs Devanagari/Arabic scripts.
                if not is_retry:
                    continue
            data = _parse_extract_thumb_json(raw)
            use_english = (
                (language and (language.lower().startswith("en") or language.upper() == "EN"))
                or (not language and _script_looks_english(script))
            )
            if wants_romanized:
                default_thumb = "WATCH NOW"
            else:
                default_thumb = "WATCH NOW" if use_english else "ASSISTA AGORA"
            thumb = (data.get("thumb_overlay_text") or "").strip().upper() or default_thumb
            why = (data.get("why") or "").strip() or None
            opts = data.get("options")
            if isinstance(opts, list):
                options = [str(x).strip().upper()[:50] for x in opts[:3] if x]
            else:
                options = []
            # Garantir sempre 3 opções: preencher com thumb se faltar
            while len(options) < 3 and thumb:
                options.append(thumb)
            options = options[:3] if options else None

            # Filtro anti-chato: se qualquer texto tiver palavra proibida, retry
            if _contains_forbidden_thumb_word(thumb):
                continue
            if options:
                if any(_contains_forbidden_thumb_word(o) for o in options):
                    continue

            return ExtractThumbnailTextResponse(
                thumb_overlay_text=thumb,
                why=why,
                options=options if options else None,
            )

        # Após 1 retry ainda veio palavra proibida: devolve mesmo assim (fallback)
        return ExtractThumbnailTextResponse(
            thumb_overlay_text=thumb,
            why=why,
            options=options if options else None,
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error extracting thumbnail text: {str(e)}",
        )


@router.post("/predict-ctr", response_model=CTRPredictResponse)
def predict_ctr(
    request_data: CTRPredictRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Motor G: CTR Predictor. Analisa thumbnail (image_url ou image_id) + título com Gemini Vision.
    Retorna nota 0-100, status (flop_risk | potencial | viral_ready), pontos fortes, sugestão e dicas.
    """
    try:
        image_url = request_data.image_url
        image_id = request_data.image_id
        # blob: URLs não funcionam no servidor
        if image_url and image_url.strip().lower().startswith("blob:"):
            image_url = None
        # Path do nosso storage (/api/llm/generated-image/xxx) requer auth; usar image_id
        if image_url and "/generated-image/" in image_url and not image_id:
            parts = image_url.rstrip("/").split("/")
            if parts:
                image_id = (parts[-1] or "").split("?")[0] or None
                image_url = None
        if not image_url and image_id:
            content = get_generated_image_content(image_id, current_user.id)
            if content:
                import base64
                raw_bytes, media_type = content
                b64 = base64.b64encode(raw_bytes).decode("ascii")
                image_url = f"data:{media_type};base64,{b64}"
        if not image_url or len(image_url) < 10:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Informe image_url (data URL ou URL) ou image_id (path da imagem no storage).",
            )
        llm_service = get_llm_service(db)
        prompt = f"""{CTR_PREDICT_SYSTEM}

TÍTULO DO VÍDEO: {request_data.video_title}

Analise a imagem anexa (thumbnail) e o título acima. Retorne o JSON com score, strengths, suggestion e tips."""

        result = llm_service.generate_content_vision(
            user_id=str(current_user.id),
            image_url=image_url,
            prompt=prompt,
            request_type="ctr_predict",
            max_tokens=600,
            temperature=0.3,
        )
        raw = (result.get("content") or "").strip()
        data = _parse_ctr_predict_json(raw)
        score = max(0, min(100, int(data.get("score", 50))))
        strengths = data.get("strengths") or []
        if isinstance(strengths, list):
            strengths = [str(s).strip() for s in strengths[:5] if s]
        else:
            strengths = []
        suggestion = (data.get("suggestion") or "").strip() or None
        tips = data.get("tips") or []
        if isinstance(tips, list):
            tips = [str(t).strip() for t in tips[:6] if t]
        else:
            tips = []

        if score < 50:
            status_key = "flop_risk"
        elif score <= 80:
            status_key = "potencial"
        else:
            status_key = "viral_ready"

        return CTRPredictResponse(
            score=score,
            status_key=status_key,
            strengths=strengths,
            suggestion=suggestion,
            tips=tips,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao analisar CTR: {str(e)}",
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
        from app.api.script_locale_access import resolve_and_check_script_locale

        eff_lang = resolve_and_check_script_locale(db, request_data.language, default="pt-BR")
        language_instruction = build_script_language_instruction(eff_lang)
        niche_context = f"{request_data.niche}" + (f" / {request_data.subniche}" if request_data.subniche else "")

        title_modeling_block = ""
        if request_data.reference_video_title:
            cross = cross_language_modeling_rules(
                script_output_display_en(eff_lang),
                request_data.niche,
                request_data.subniche or "",
            )
            title_modeling_block = f"""
        MODELAGEM DE TÍTULO ATIVADA:
        - Analise o gatilho mental do título original: "{request_data.reference_video_title}"
        - Identifique o tipo de gatilho (Curiosidade / Medo / Ganho / Autoridade / Contra-intuição)
        - Mantenha EXATAMENTE o mesmo tipo de gatilho, adaptado ao nicho "{request_data.niche}"
        - NÃO copie palavras do original; copie a estrutura psicológica
        {cross}
        """

        prompt = f"""
        {language_instruction}
        {title_modeling_block}

        Gere {request_data.count or 5} títulos atraentes para vídeo do YouTube sobre "{request_data.topic}" no nicho de {niche_context}.

        Siga estas melhores práticas:
        1. Menos de 60 caracteres quando possível
        2. Use números e gatilhos emocionais
        3. Inclua palavras-chave relevantes
        4. Crie curiosidade ou promessa clara de valor
        5. Seja específico e orientado a resultado

        Formate como uma lista numerada simples, sem explicações adicionais.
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
                "language": eff_lang,
                "provider": result["provider"],
                "model": result["model"],
                "tokens_used": result["tokens_used"],
                "cost_usd": result["cost_usd"],
                "reference_video_title": request_data.reference_video_title,
                "modeled": bool(request_data.reference_video_title),
            }
        }
        
    except HTTPException:
        raise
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
        from app.api.script_locale_access import resolve_and_check_script_locale

        eff_lang = resolve_and_check_script_locale(db, request_data.language, default="pt-BR")
        result = generate_video_ideas_impl(
            db=db,
            user_id=str(current_user.id),
            niche=request_data.niche,
            subniche=request_data.subniche,
            count=request_data.count or 5,
            content_type=request_data.content_type,
            language=eff_lang,
            provider=request_data.provider,
            model=request_data.model,
        )
        result["ideas"] = result["ideas"][: request_data.count or 5]
        return result
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error generating ideas: {str(e)}"
        )


def _professional_script_prompt_extra(
    *,
    language: str,
    niche: str,
    subniche: str,
    max_words: Optional[int],
) -> str:
    """
    Instruções para roteiro profissional na geração (proporção por bloco, aderência ao nicho, fechamento sem repetir lista).
    Não substitui pós-processamento de rebalanceamento — orienta o modelo na origem.
    """
    family = script_language_prompt_family(language)
    display_target = script_output_display_en(language)
    n = (niche or "").strip() or "o nicho do usuário"
    sn = (subniche or "").strip() or "o subnicho do usuário"

    def _budget_lines_pt() -> list[str]:
        if max_words and max_words >= 300:
            mw = max_words
            g1, g2 = max(40, int(mw * 0.12)), int(mw * 0.17)
            d1, d2 = int(mw * 0.16), int(mw * 0.24)
            m_min = int(mw * 0.45)
            f1, f2 = int(mw * 0.07), int(mw * 0.14)
            return [
                f"ORÇAMENTO ORIENTATIVO (~{mw} palavras no roteiro completo):",
                f"- [GANCHO]: só a abertura; NÃO listar todos os itens numerados aqui (no máximo 1 frase de preview). Alvo ~{g1}–{g2} palavras.",
                f"- [DESENVOLVIMENTO]: ponte problema→promessa; sem enumeração completa dos pontos. Alvo ~{d1}–{d2} palavras.",
                f"- [CONTEÚDO PRINCIPAL]: TODO o ensino, dados e itens prometidos no título (maior parte do texto). Busque pelo menos ~{m_min} palavras de substância quando o título prometer lista longa.",
                f"- [FECHAMENTO]: 2–4 frases de síntese + 1 CTA forte. PROIBIDO repetir a lista inteira do conteúdo principal; PROIBIDO um segundo bloco tipo 'item 1 ao N'. Alvo ~{f1}–{f2} palavras.",
            ]
        return [
            "PROPORÇÃO: gancho curto; desenvolvimento enxuto; quase todo o ensino no [CONTEÚDO PRINCIPAL]; [FECHAMENTO] só síntese + CTA, sem repetir hacks/lista.",
        ]

    def _budget_lines_en() -> list[str]:
        if max_words and max_words >= 300:
            mw = max_words
            g1, g2 = max(40, int(mw * 0.12)), int(mw * 0.17)
            d1, d2 = int(mw * 0.16), int(mw * 0.24)
            m_min = int(mw * 0.45)
            f1, f2 = int(mw * 0.07), int(mw * 0.14)
            return [
                f"WORD BUDGET GUIDE (~{mw} words total):",
                f"- [GANCHO]: opening only; do NOT enumerate every numbered item (at most one preview sentence). Target ~{g1}–{g2} words.",
                f"- [DESENVOLVIMENTO]: bridge problem→promise; no full list of hacks here. Target ~{d1}–{d2} words.",
                f"- [CONTEÚDO PRINCIPAL]: ALL teaching, numbers, and items promised in the title (bulk of the script). Aim for at least ~{m_min} substantive words when the title promises a long list.",
                f"- [FECHAMENTO]: 2–4 sentences recap + one strong CTA. FORBIDDEN to repeat the full main-content list; FORBIDDEN a second 'items 1 through N' block. Target ~{f1}–{f2} words.",
            ]
        return [
            "PROPORTIONS: short hook; lean setup; most teaching in [CONTEÚDO PRINCIPAL]; [FECHAMENTO] is recap + CTA only—no repeated hack list.",
        ]

    def _budget_lines_es() -> list[str]:
        if max_words and max_words >= 300:
            mw = max_words
            g1, g2 = max(40, int(mw * 0.12)), int(mw * 0.17)
            d1, d2 = int(mw * 0.16), int(mw * 0.24)
            m_min = int(mw * 0.45)
            f1, f2 = int(mw * 0.07), int(mw * 0.14)
            return [
                f"ORIENTACIÓN DE PALABRAS (~{mw} en total):",
                f"- [GANCHO]: solo apertura; NO enumerar todos los ítems (máx. 1 frase de adelanto). Objetivo ~{g1}–{g2} palabras.",
                f"- [DESENVOLVIMENTO]: puente problema→promesa; sin lista completa aquí. Objetivo ~{d1}–{d2} palabras.",
                f"- [CONTEÚDO PRINCIPAL]: TODA la enseñanza, datos e ítems del título (la mayor parte). Mín. ~{m_min} palabras sustantivas si el título promete lista larga.",
                f"- [FECHAMENTO]: 2–4 frases de síntesis + 1 CTA. PROHIBIDO repetir la lista completa del bloque principal. Objetivo ~{f1}–{f2} palabras.",
            ]
        return [
            "PROPORCIONES: gancho breve; desarrollo ligero; casi todo el contenido en [CONTEÚDO PRINCIPAL]; [FECHAMENTO] solo síntesis + CTA.",
        ]

    if family in ("pt-br", "pt-pt"):
        head = [
            "DISCIPLINA DE ROTEIRO PROFISSIONAL (qualidade na geração, sem inflar um único bloco):",
            f'- Exemplos, analogias e histórias devem fazer sentido em "{n}" / "{sn}".',
            "- PROIBIDO: metáforas de aviação (avião, piloto, hangar, pista, cabine, altitude, jato) salvo se nicho/subnicho forem explicitamente aviação ou aeronáutica.",
            "- Não invente setores paralelos só para preencher.",
            "- Texto puro para narração: sem markdown (**negrito**), sem # títulos.",
        ]
        return "\n".join(head + _budget_lines_pt()) + "\n\n"
    if family == "es":
        head = [
            "GUION PROFESIONAL (calidad al generar, sin hinchar un solo bloque):",
            f'- Ejemplos y analogías deben encajar en "{n}" / "{sn}".',
            "- PROHIBIDO: metáforas de aviación (avión, piloto, hangar, pista, cabina, altitud, jet) salvo que el nicho sea explícitamente aviación.",
            "- No inventes otras industrias solo para rellenar.",
            "- Texto plano: sin markdown (**negrita**), sin títulos con #.",
        ]
        return "\n".join(head + _budget_lines_es()) + "\n\n"
    head = [
        "PROFESSIONAL SCRIPT DISCIPLINE (quality at generation—do not stuff one section with everything):",
        f'- Examples and metaphors MUST fit "{n}" / "{sn}".',
        "- FORBIDDEN: aviation metaphors (planes, pilots, hangars, runway, cockpit, altitude, jets) unless the niche is explicitly aviation/flying.",
        "- Do not invent unrelated industries to pad the script.",
        "- Plain narration text only: no markdown (**bold**), no # headings.",
    ]
    if family == "generic":
        head.append(
            f"- LANGUAGE LOCK: every narration line must be in {display_target} under the structural markers; "
            "the markers [GANCHO]/[DESENVOLVIMENTO]/… are labels only."
        )
    out = "\n".join(head + _budget_lines_en()) + "\n\n"
    return out


def _build_modeling_block(
    reference_video_title: Optional[str],
    hook_style: Optional[str],
    niche: str = "",
    subniche: str = "",
    *,
    output_language_display_en: Optional[str] = None,
) -> str:
    """Monta o bloco de instrução de modelagem para injetar no prompt quando há vídeo de referência."""
    if not reference_video_title:
        return ""
    hook_template = HOOK_TEMPLATES.get(hook_style or "", "")
    hook_instruction = (
        f"\nEstilo de Gancho obrigatório: '{hook_style}'\nTemplate de referência: {hook_template}"
        if hook_template else ""
    )
    niche_line = ""
    if (niche or subniche).strip():
        niche_line = (
            f'\n- Analogias e exemplos devem soar naturais em "{niche.strip()}" / "{subniche.strip()}". '
            "Evite metáforas de aviação ou setores que não combinem com esse nicho.\n"
        )
    cross = ""
    if output_language_display_en:
        cross = "\n" + cross_language_modeling_rules(output_language_display_en, niche, subniche) + "\n"
    return f"""
MODO DE MODELAGEM ATIVADO:
Você é um Roteirista Sênior com foco em retenção extrema.
Sua tarefa: MODELAR o vídeo de sucesso "{reference_video_title}".
- NÃO copie o conteúdo; copie a ESPINHA DORSAL (como o criador organiza as informações).
- Mantenha o Gatilho Mental do título original (Curiosidade, Medo, Ganho, Autoridade).{hook_instruction}
- Use PUNCHLINE (quebra de padrão ou curiosidade) a cada ~30 segundos.
- O CTA final deve criar loop para o próximo vídeo.{niche_line}{cross}
"""


# Words-per-second médios por família de idioma (TTS narrado, ritmo de retenção).
# Usado para converter "duração dos beats" em "orçamento de palavras". Valores
# conservadores: melhor ficar abaixo do limite do que estourar e ter de cortar.
_RETENTION_WPS_BY_LANG: dict[str, float] = {
    "pt": 2.4,
    "es": 2.5,
    "en": 2.6,
    "fr": 2.4,
    "it": 2.5,
    "de": 2.2,
    "hi": 3.0,  # Hinglish romanizado: palavras curtas, fala rápida
    "ur": 3.0,
    "ja": 2.7,  # Romaji
    "zh": 2.7,  # Pinyin
    "ko": 2.6,
}


def _retention_seconds_from_value(v: Any) -> Optional[float]:
    """Aceita seg numéricos OU "mm:ss"/"hh:mm:ss" e devolve segundos float."""
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip()
    if not s:
        return None
    if ":" in s:
        try:
            parts = s.split(":")
            secs = 0.0
            for p in parts:
                secs = secs * 60.0 + float(p)
            return secs
        except (TypeError, ValueError):
            return None
    try:
        return float(s)
    except (TypeError, ValueError):
        return None


def _retention_format_mmss(seconds: float) -> str:
    s = max(0, int(round(seconds)))
    return f"{s // 60}:{s % 60:02d}"


def _retention_wps_for(language: str) -> float:
    code = (language or "").strip().lower()
    if not code:
        return 2.5
    head = code.split("-", 1)[0]
    return _RETENTION_WPS_BY_LANG.get(head, 2.5)


def _compute_retention_word_budget(
    beats: List[dict[str, Any]],
    *,
    language: str,
    max_words: Optional[int],
) -> Optional[dict[str, Any]]:
    """Constrói o bloco de retenção do prompt com orçamento de palavras por beat.

    Retorna `{"block": str, "effective_max_words": int}` ou None se nenhum beat
    válido. Cada beat ganha um alvo concreto (ex.: "ALVO: 14 palavras"); a soma
    define o teto efectivo de `max_words` — assim o LLM deixa de inventar
    "barriga" filosófica para esticar o roteiro até `max_words` quando o vídeo
    de referência tem só 4 minutos.
    """
    wps = _retention_wps_for(language)
    items: List[dict[str, Any]] = []
    for b in beats:
        if not isinstance(b, dict):
            continue
        s = _retention_seconds_from_value(b.get("start"))
        e = _retention_seconds_from_value(b.get("end"))
        if s is None or e is None:
            continue
        if e <= s:
            continue
        items.append(
            {
                "start": s,
                "end": e,
                "label": (b.get("label") or "").strip(),
                "notes": (b.get("notes") or b.get("summary") or "").strip(),
            }
        )
    if not items:
        return None

    total_seconds = sum(it["end"] - it["start"] for it in items)
    # Buffer de 10%: dá margem ao LLM mas continua muito abaixo de "max_words" inflado.
    effective_max_words = max(80, int(round(total_seconds * wps * 1.10)))
    if max_words and max_words > 0:
        effective_max_words = min(effective_max_words, int(max_words))

    lines: List[str] = []
    for it in items:
        dur = it["end"] - it["start"]
        target = max(4, int(round(dur * wps)))
        ln = (
            f"- {_retention_format_mmss(it['start'])}–{_retention_format_mmss(it['end'])}"
            f" (~{int(round(dur))}s, ALVO: {target} palavras)"
        )
        if it["label"]:
            ln += f" [{it['label']}]"
        if it["notes"]:
            ln += f" — {it['notes']}"
        lines.append(ln)

    block = (
        "\n\nDADOS DE RETENÇÃO (PicoClaw; beats com tempos exatos do vídeo modelado):\n"
        + "\n".join(lines)
        + (
            "\n\nREGRAS DE RETENÇÃO (OBRIGATÓRIAS — sobrepõem qualquer outro orçamento):\n"
            "1. Distribua o roteiro pelos beats acima, na ordem.\n"
            "2. Em cada parágrafo, escreva no MÁXIMO o nº de palavras de «ALVO» do beat correspondente "
            "(±10%). Não estique para encher max_words.\n"
            "3. Comece cada parágrafo com o tempo inline em formato `mm:ss-mm:ss` (ex.: `0:00-0:09`) "
            "ANTES do texto da narração.\n"
            "4. Cadência sincopada: frases curtas, viradas a cada 8–12s, sem prólogos filosóficos.\n"
            "5. Mantém os 4 marcadores [GANCHO]/[DESENVOLVIMENTO]/[CONTEÚDO PRINCIPAL]/[FECHAMENTO]; "
            "agrupa beats consecutivos no bloco em que se encaixam tematicamente.\n"
            f"6. ORÇAMENTO TOTAL DO ROTEIRO: ~{effective_max_words} palavras "
            f"({int(round(total_seconds))}s × {wps:.1f} palavras/s). PROIBIDO ultrapassar."
        )
    )
    return {"block": block, "effective_max_words": effective_max_words}


def generate_script_impl(
    db: Session,
    user_id: str,
    niche: str,
    subniche: str,
    topic: Optional[str] = None,
    idea_description: Optional[str] = None,
    duration_minutes: int = 10,
    style: str = "educational",
    language: str = "pt-BR",
    provider: Optional[str] = None,
    model: Optional[str] = None,
    reference_video_title: Optional[str] = None,
    reference_retention_beats: Optional[dict[str, Any]] = None,
    hook_style: Optional[str] = None,
    max_words: Optional[int] = None,
    *,
    subscription_plan: Optional[str] = None,
    llm_config_id: Optional[str] = None,
    use_platform_runpod: bool = False,
    strict_retention: bool = False,
) -> Dict[str, Any]:
    """
    Gera um script de vídeo via LLM. Usado pelo endpoint /generate-script e pelo starter (Meu Lançamento).
    Quando reference_video_title é fornecido, ativa o modo de modelagem estrutural.
    Retorna {"script": str, "metadata": {...}}.

    strict_retention: com beats PicoClaw, se True e a validação pós-LLM falhar,
    levanta HTTP 422 (detalhe = RetentionValidationResult em JSON) em vez de devolver o roteiro.
    """
    from app.api.script_locale_access import resolve_and_check_script_locale

    llm_service = get_llm_service(db)
    language = resolve_and_check_script_locale(db, language, default="pt-BR")
    lang_l = (language or "").strip().lower()
    wants_romanized = (
        lang_l.startswith("hi")
        or lang_l.startswith("hindi")
        or lang_l.startswith("ur")
        or lang_l.startswith("urdu")
        or lang_l.startswith("ja")
        or lang_l.startswith("japanese")
        or lang_l.startswith("zh")
        or lang_l.startswith("chinese")
        or lang_l.startswith("ko")
        or lang_l.startswith("korean")
    )
    forbidden_script_re = re.compile(r"[\u0900-\u097F\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\u3040-\u309F\u30A0-\u30FF\u3400-\u4DBF\u4E00-\u9FFF\uAC00-\uD7AF]")
    language_instruction = build_script_language_instruction(language)
    if wants_romanized:
        language_instruction += (
            "\n\nREGRA CRÍTICA (SEM EXCEÇÃO): gere o roteiro usando SOMENTE caracteres LATINOS (romanização). "
            "PROIBIDO qualquer escrita nativa (Devanagari, árabe/urdu, japonês, chinês, coreano). "
            "Escreva foneticamente no alfabeto latino (ex.: Romaji / Pinyin / romanized Urdu / Hinglish)."
        )
    _out_display = script_output_display_en(language)

    modeling_block = _build_modeling_block(
        reference_video_title,
        hook_style,
        niche=niche,
        subniche=subniche,
        output_language_display_en=_out_display,
    )
    retention_block = ""
    retention_budget_max_words: Optional[int] = None
    if reference_retention_beats and isinstance(reference_retention_beats, dict):
        try:
            beats = reference_retention_beats.get("beats")
            if isinstance(beats, list) and beats:
                budget = _compute_retention_word_budget(
                    beats[:24], language=language, max_words=max_words
                )
                if budget is not None:
                    retention_block = budget["block"]
                    retention_budget_max_words = budget["effective_max_words"]
        except Exception:
            retention_block = ""

    # PicoClaw entregou beats com tempos exatos: o teto de palavras passa a ser
    # físico (duração do vídeo × words-per-second do idioma). Sem isto, com
    # max_words=2000 o LLM escrevia 1200 palavras de "barriga" filosófica para um
    # vídeo de 4 min — destruindo retenção.
    if retention_budget_max_words is not None:
        max_words = retention_budget_max_words
    hook_template = HOOK_TEMPLATES.get(hook_style or "beneficio", "")

    list_count = 0
    if topic:
        _m = re.search(r"\b(?:top|os?|as?)\s*(\d+)\b", topic, re.I)
        if _m:
            list_count = int(_m.group(1))

    content_instruction = (
        f"Desenvolva TODOS os {list_count} itens prometidos no título, numerados de 1 a {list_count}, "
        f"cada um com descrição detalhada e uma frase de impacto (punchline)."
        if list_count >= 4
        else "Desenvolva os pontos principais com detalhes e uma frase de impacto a cada ~30s."
    )

    word_limit_instruction = ""
    if max_words:
        word_limit_instruction = f"LIMITE MÁXIMO DE PALAVRAS: {max_words}. NÃO ULTRAPASSE ESTE LIMITE. Seja conciso e direto.\n"

    professional_extra = _professional_script_prompt_extra(
        language=language,
        niche=niche,
        subniche=subniche,
        max_words=max_words,
    )

    prompt = (
        f"{language_instruction}\n\n"
        f"{RETENTION_COPYWRITER_RULES}\n"
        + (f"{modeling_block}\n" if modeling_block else "")
        + (f"{retention_block}\n" if retention_block else "")
        + f"{word_limit_instruction}"
        + professional_extra
        + f"ESTILO DE GANCHO: {hook_style or 'beneficio'}. Template: {hook_template}\n"
        f"NICHO: {niche} / {subniche}. Duração: {duration_minutes} min. Estilo do vídeo: {style}\n\n"
    )
    if topic or idea_description:
        prompt += (
            f"\nBaseie o conteúdo nesta ideia:\n"
            f"Título/tema: {topic or 'Não especificado'}\n"
            f"Descrição: {idea_description or 'Não especificada'}\n"
        )

    prompt += (
        f"\nESTRUTURE o roteiro OBRIGATORIAMENTE nestes 4 blocos com os marcadores exatos:\n\n"
        f"[GANCHO]\n(primeiros 15-45s — soco no estômago: dor ou promessa. SEM 'Neste vídeo' ou 'Olá'. Não antecipe aqui a lista inteira de itens do título.)\n\n"
        f"[DESENVOLVIMENTO]\n(contexto e credibilidade — ~60s. Onde o espectador sofre hoje? Sem enumerar todos os itens; isso fica no bloco principal.)\n\n"
        f"[CONTEÚDO PRINCIPAL]\n({content_instruction})\n\n"
        f"[FECHAMENTO]\n(síntese breve + CTA com loop. NÃO repita a lista completa do conteúdo principal nem reenumere todos os itens.)\n\n"
        "CRÍTICO: cada bloco deve ter texto de narração real e substancial. "
        "É inválido deixar [DESENVOLVIMENTO], [CONTEÚDO PRINCIPAL] ou [FECHAMENTO] vazios ou só com espaços.\n"
        "Use só estes quatro rótulos em português, grafia fixa: não inventes [DESENVOLOPPEMENT], [FERMETURE], "
        "[DESENVOLVEMENT] nem um segundo [DESENVOLVIMENTO] vazio.\n"
        f"Use apenas texto puro: sem HTML, sem markdown. Parágrafos curtos (máx. 2 frases) para narração.\n"
    )
    script_max_tokens = max(2000, list_count * 300) if list_count >= 4 else 2000
    if max_words:
        script_max_tokens = max(script_max_tokens, min(12000, int(max_words * 2.8) + 1000))
    # Pavimento baixo: Gemini (thinking) + línguas aglutinantes cortavam só no [GANCHO].
    script_max_tokens = max(script_max_tokens, 4096)

    allow_rp = subscription_allows_platform_script_runpod(subscription_plan)
    if use_platform_runpod:
        if not allow_rp:
            raise ValueError(
                "RunPod da plataforma está disponível apenas nos planos Pro e Enterprise."
            )
        if not platform_script_runpod_api_key_configured(db) or not resolve_platform_script_runpod_llm_config(
            db
        ):
            raise ValueError(
                "RunPod da plataforma não está configurado. O administrador deve definir a chave em Admin."
            )

    result = llm_service.generate_content(
        user_id=user_id,
        prompt=prompt,
        request_type="script_generation",
        max_tokens=script_max_tokens,
        temperature=0.7,
        provider=provider,
        model=model,
        preferred_llm_config_id=(None if use_platform_runpod else llm_config_id),
        use_platform_runpod=bool(use_platform_runpod),
        allow_platform_runpod=allow_rp,
    )
    raw_first = (result.get("content") or "").strip()
    if wants_romanized and forbidden_script_re.search(raw_first or ""):
        prompt_retry = (
            prompt
            + "\n\nFINAL WARNING: OUTPUT MUST BE LATIN CHARACTERS ONLY (romanization). "
            + "DO NOT OUTPUT ANY DEVANAGARI/ARABIC/CJK/HANGUL CHARACTERS. "
            + "If unsure, spell phonetically in Latin.\n"
        )
        result = llm_service.generate_content(
            user_id=user_id,
            prompt=prompt_retry,
            request_type="script_generation",
            max_tokens=script_max_tokens,
            temperature=0.55,
            provider=provider,
            model=model,
            preferred_llm_config_id=(None if use_platform_runpod else llm_config_id),
            use_platform_runpod=bool(use_platform_runpod),
            allow_platform_runpod=allow_rp,
        )
        raw_first = (result.get("content") or "").strip()

    raw_script = _dedupe_and_clean_marked_script(
        _normalize_script_text_for_markers(normalize_typo_marked_script_markers(raw_first))
    )
    # Se o modelo ignorar os marcadores (caso comum em pedidos longos), normalizamos aqui
    # antes da heurística de completude. Deixar isto para o starter embrulhava só o gancho
    # em [GANCHO] e criava [DESENVOLVIMENTO]/[CONTEÚDO PRINCIPAL]/[FECHAMENTO] vazios
    # sem acionar retry.
    if raw_script and not _has_all_modeled_markers(raw_script):
        hook_guess, script_guess = _parse_hook_and_script(raw_script)
        raw_script = ensure_modeled_script_markers(script_guess or raw_script, hook_guess)
    script_completion_retries = 0
    max_completion_rounds = 2
    for _completion_round in range(max_completion_rounds):
        need_rest = _marked_script_needs_completion_attempt(raw_script, max_words)
        need_hook = _marked_gancho_truncated(raw_script)
        if not need_rest and not need_hook:
            break
        comp_max = min(
            16384,
            max(script_max_tokens, int((max_words or 800) * 3.2) + 2000),
        )
        comp_prompt = _build_marked_script_completion_prompt(
            language_instruction=language_instruction,
            modeling_block=modeling_block,
            word_limit_instruction=word_limit_instruction,
            professional_extra=professional_extra,
            niche=niche,
            subniche=subniche,
            topic=topic,
            idea_description=idea_description,
            duration_minutes=duration_minutes,
            style=style,
            hook_style=hook_style,
            raw_incomplete=raw_script,
            max_words=max_words,
            gancho_truncated=need_hook,
            body_sections_empty=need_rest,
        )
        if wants_romanized:
            comp_prompt = (
                comp_prompt
                + "\n\nFINAL WARNING: OUTPUT MUST BE LATIN CHARACTERS ONLY (romanization). "
                + "DO NOT OUTPUT ANY DEVANAGARI/ARABIC/CJK/HANGUL CHARACTERS. "
                + "Spell phonetically in Latin.\n"
            )
        try:
            result2 = llm_service.generate_content(
                user_id=user_id,
                prompt=comp_prompt,
                request_type="script_generation",
                max_tokens=comp_max,
                temperature=0.62 if _completion_round == 0 else 0.58,
                provider=provider,
                model=model,
                preferred_llm_config_id=(None if use_platform_runpod else llm_config_id),
                use_platform_runpod=bool(use_platform_runpod),
                allow_platform_runpod=allow_rp,
            )
            raw2 = (result2.get("content") or "").strip()
            if wants_romanized and forbidden_script_re.search(raw2 or ""):
                # Ignore this completion output; keep current raw_script.
                continue
            if raw2:
                raw_script = _dedupe_and_clean_marked_script(_merge_marked_sections_from_completion(raw_script, raw2))
                script_completion_retries += 1
                result["tokens_used"] = int(result.get("tokens_used") or 0) + int(
                    result2.get("tokens_used") or 0
                )
                if result2.get("cost_usd") is not None and result.get("cost_usd") is not None:
                    try:
                        result["cost_usd"] = float(result["cost_usd"]) + float(result2["cost_usd"])
                    except (TypeError, ValueError):
                        pass
        except Exception:
            import logging

            logging.getLogger(__name__).warning(
                "script completion retry failed (keeping current LLM output)",
                exc_info=True,
            )
            break

    # Fallback: muitos modelos só devolvem [GANCHO] + marcadores vazios — gera só os 3 blocos do corpo.
    if _marked_script_needs_completion_attempt(raw_script, max_words) or _marked_gancho_truncated(
        raw_script
    ):
        bodies_fb = _parse_marked_script_bodies(raw_script)
        gancho_fb = (bodies_fb.get("[GANCHO]") or "").strip()
        if gancho_fb:
            solo_prompt = _build_standalone_body_sections_prompt(
                language_instruction=language_instruction,
                modeling_block=modeling_block,
                niche=niche,
                subniche=subniche,
                topic=topic,
                idea_description=idea_description,
                max_words=max_words,
                gancho_reference=gancho_fb,
            )
            solo_max = min(16384, max(6000, int((max_words or 800) * 3.5) + 2500))
            try:
                result_solo = llm_service.generate_content(
                    user_id=user_id,
                    prompt=solo_prompt,
                    request_type="script_generation",
                    max_tokens=solo_max,
                    temperature=0.52,
                    provider=provider,
                    model=model,
                    preferred_llm_config_id=(None if use_platform_runpod else llm_config_id),
                    use_platform_runpod=bool(use_platform_runpod),
                    allow_platform_runpod=allow_rp,
                )
                raw_solo = _dedupe_and_clean_marked_script(
                    _normalize_script_text_for_markers(
                        normalize_typo_marked_script_markers((result_solo.get("content") or "").strip())
                    )
                )
                if raw_solo:
                    raw_script = _dedupe_and_clean_marked_script(_merge_marked_sections_from_completion(raw_script, raw_solo))
                    script_completion_retries += 1
                    result["tokens_used"] = int(result.get("tokens_used") or 0) + int(
                        result_solo.get("tokens_used") or 0
                    )
                    if result_solo.get("cost_usd") is not None and result.get("cost_usd") is not None:
                        try:
                            result["cost_usd"] = float(result["cost_usd"]) + float(result_solo["cost_usd"])
                        except (TypeError, ValueError):
                            pass
            except Exception:
                import logging

                logging.getLogger(__name__).warning(
                    "standalone body-section generation failed",
                    exc_info=True,
                )

    narration_ready_text = get_clean_narration_text(raw_script)

    word_count = len(narration_ready_text.split())
    exceeded_limit = bool(max_words and word_count > max_words)

    retention_validation: Optional[dict[str, Any]] = None
    if reference_retention_beats and isinstance(reference_retention_beats, dict):
        _rb = reference_retention_beats.get("beats")
        if isinstance(_rb, list) and len(_rb) >= 1:
            try:
                from app.services.script_retention_validation import validate_script_retention

                retention_validation = validate_script_retention(
                    raw_script,
                    reference_retention_beats,
                    language,
                )
            except Exception as exc:
                import logging

                logging.getLogger(__name__).warning(
                    "retention_validation_failed user_id=%s err=%s",
                    user_id,
                    exc,
                    exc_info=True,
                )
                retention_validation = {
                    "is_valid": False,
                    "skipped": True,
                    "reason": "validator_exception",
                    "detail": str(exc)[:200],
                }

    if strict_retention and retention_validation is not None and not retention_validation.get(
        "is_valid", True
    ):
        from app.schemas.script_generation import RetentionValidationResult

        try:
            _detail_payload = RetentionValidationResult.model_validate(
                retention_validation
            ).model_dump()
        except Exception:
            _detail_payload = dict(retention_validation)
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=_detail_payload,
        )

    metadata: Dict[str, Any] = {
        "niche": niche,
        "subniche": subniche,
        "provider": result["provider"],
        "model": result["model"],
        "byok_provider": result["provider"],
        "byok_model": result["model"],
        "byok_config_id": result.get("config_id"),
        "tokens_used": result["tokens_used"],
        "cost_usd": result["cost_usd"],
        "reference_video_title": reference_video_title,
        "hook_style": hook_style,
        "modeled": bool(reference_video_title),
        "word_count": word_count,
        "word_limit": max_words,
        "exceeded_limit": exceeded_limit,
        "script_pipeline": "single_call",
        "use_platform_runpod": bool(use_platform_runpod),
        "script_completion_retries": script_completion_retries,
    }
    if retention_validation is not None:
        metadata["retention_validation"] = retention_validation

    return {
        "script": raw_script,
        "formatted_script": raw_script,
        "narration_ready_text": narration_ready_text,
        "metadata": metadata,
    }


def _extract_gancho_from_marked_script(script: str) -> str:
    """Extrai o texto do bloco [GANCHO] de um roteiro modelado."""
    if not script:
        return ""
    match = re.search(
        r"\[GANCHO\]\s*(.*?)(?=\[DESENVOLVIMENTO\]|\[CONTEÚDO PRINCIPAL\]|\[FECHAMENTO\]|$)",
        script,
        re.S | re.I,
    )
    if match:
        return match.group(1).strip()[:400]
    first = script.split("\n\n")[0] if "\n\n" in script else script.split("\n")[0]
    return first.strip()[:300]


# Roteiros modelados: split sem destruir blocos (usado pelo Meu Lançamento).
_MARKED_SCRIPT_SPLIT_RE = re.compile(
    r"(?i)(\[GANCHO\]|\[DESENVOLVIMENTO\]|\[CONTEÚDO PRINCIPAL\]|\[CONTEUDO PRINCIPAL\]|\[FECHAMENTO\])\s*",
)
_MARKERS_ORDER = (
    "[GANCHO]",
    "[DESENVOLVIMENTO]",
    "[CONTEÚDO PRINCIPAL]",
    "[FECHAMENTO]",
)
# Mínimo de palavras por bloco ao encolher (evita sumir seção inteira de uma vez).
_MIN_WORDS_FLOOR_MARKED = {
    "[GANCHO]": 18,
    "[DESENVOLVIMENTO]": 12,
    "[CONTEÚDO PRINCIPAL]": 24,
    "[FECHAMENTO]": 8,
}
# Em empate de tamanho, encolher primeiro o gancho (caso típico: gancho longo “come” o limite).
_TRIM_TIE_ORDER = {
    "[GANCHO]": 0,
    "[DESENVOLVIMENTO]": 1,
    "[CONTEÚDO PRINCIPAL]": 2,
    "[FECHAMENTO]": 3,
}


def _canon_script_block_marker(label: str) -> Optional[str]:
    u = (label or "").strip().upper()
    if u == "[CONTEUDO PRINCIPAL]":
        return "[CONTEÚDO PRINCIPAL]"
    for m in _MARKERS_ORDER:
        if m.upper() == u:
            return m
    return None


def _rebuild_marked_script_from_bodies(bodies: dict[str, str]) -> str:
    chunks: List[str] = []
    for m in _MARKERS_ORDER:
        body = (bodies.get(m) or "").strip()
        chunks.append(f"{m}\n{body}")
    return "\n\n".join(chunks).strip()


def _parse_marked_script_bodies(text: str) -> dict[str, str]:
    """Extrai corpos por marcador [GANCHO]…[FECHAMENTO] (mesma lógica que enforce_max_words)."""
    bodies: dict[str, str] = {m: "" for m in _MARKERS_ORDER}
    t = (text or "").strip()
    if not t or "[GANCHO]" not in t.upper():
        return bodies
    parts = _MARKED_SCRIPT_SPLIT_RE.split(t)
    prefix = (parts[0] or "").strip()
    ordered: List[tuple[str, str]] = []
    i = 1
    while i < len(parts):
        raw_label = parts[i]
        canon = _canon_script_block_marker(raw_label)
        body = (parts[i + 1] if i + 1 < len(parts) else "").strip()
        if canon:
            ordered.append((canon, body))
        i += 2

    if prefix and ordered:
        mk0, bd0 = ordered[0]
        ordered[0] = (mk0, (prefix + "\n\n" + bd0).strip() if bd0 else prefix)

    if not ordered:
        return bodies

    for mk, bd in ordered:
        if mk in bodies:
            if bodies[mk]:
                bodies[mk] = (bodies[mk] + "\n\n" + bd).strip()
            else:
                bodies[mk] = bd
    return bodies


_DUP_DESENV_EMPTY = re.compile(
    r"(\[DESENVOLVIMENTO\])([\s\S]*?)(\n\s*\[DESENVOLVIMENTO\]\s*\n\s*)"
    r"(?=\[(?:CONTEÚDO|CONTEUDO)\s+PRINCIPAL\])",
    re.I,
)


def _normalize_script_text_for_markers(text: str) -> str:
    """NFKC + quebras consistentes (parse não falha por \r ou Unicode compat)."""
    t = unicodedata.normalize("NFKC", text or "")
    return t.replace("\r\n", "\n").replace("\r", "\n")


def normalize_typo_marked_script_markers(text: str) -> str:
    """
    Corrige marcadores mal escritos pelo LLM (ex.: francês DESENVOLVEMENT em vez de DESENVOLVIMENTO).
    Remove [DESENVOLVIMENTO] duplicado quando o modelo repete o marcador com bloco vazio.
    Transforma [FECHEMENT]/[FERMETURE] (typo FECHAMENTO) num marcador de secção.
    """
    t = text or ""
    # Gemini inventa grafias FR próximas de «développement» / «fermeture»
    t = re.sub(r"\[DESENVOLOPPEMENT\]", "[DESENVOLVIMENTO]", t, flags=re.I)
    t = re.sub(r"\[DESENVOLOPEMENT\]", "[DESENVOLVIMENTO]", t, flags=re.I)
    t = re.sub(r"\[DESENVOLVEMENT\]", "[DESENVOLVIMENTO]", t, flags=re.I)
    t = re.sub(r"\[DESENVOLVEMEMT\]", "[DESENVOLVIMENTO]", t, flags=re.I)
    while True:
        new_t = _DUP_DESENV_EMPTY.sub(lambda m: m.group(1) + m.group(2), t)
        if new_t == t:
            break
        t = new_t
    t = re.sub(r"\s*\[FECHEMENT\]\s*", "\n\n[FECHAMENTO]\n", t)
    t = re.sub(r"\s*\[FERMETURE\]\s*", "\n\n[FECHAMENTO]\n", t)
    _dup_fe = re.compile(r"\n\s*\[FECHAMENTO\]\s*\n\s*\[FECHAMENTO\]", re.I)
    while _dup_fe.search(t):
        t = _dup_fe.sub("\n[FECHAMENTO]", t)
    return t


def _dedupe_and_clean_marked_script(text: str) -> str:
    """
    Remove duplicações comuns de marcadores e linhas soltas de marcador dentro do corpo.
    Ex.: "[DESENVOLVIMENTO]\\n[DESENVOLVIMENTO]\\n" ou corpo começando com o mesmo marcador novamente.
    """
    t = (text or "").strip()
    if not t:
        return t

    markers = ("GANCHO", "DESENVOLVIMENTO", "CONTEÚDO PRINCIPAL", "CONTEUDO PRINCIPAL", "FECHAMENTO")
    # 1) Colapsa repetições consecutivas do MESMO marcador
    for mk in markers:
        rx = re.compile(rf"(\n\s*\[{re.escape(mk)}\]\s*\n)+", re.I)
        # garante pelo menos um \n antes (evita quebrar início de string)
        t = rx.sub(lambda m: "\n[" + mk + "]\n", "\n" + t).lstrip("\n")

    # 2) Remove uma linha de marcador solta logo após abrir a seção
    #    Ex.: [DESENVOLVIMENTO]\n[DESENVOLVIMENTO]\nTexto...
    for mk in markers:
        rx2 = re.compile(rf"(\[{re.escape(mk)}\]\s*\n)\s*\[{re.escape(mk)}\]\s*\n", re.I)
        while rx2.search(t):
            t = rx2.sub(r"\1", t)

    return t.strip()


def _gancho_body_looks_truncated(body: str) -> bool:
    """Heurística: resposta cortada no meio (vírgula + letra, sem ponto final, verbo a meio)."""
    b = (body or "").strip()
    if len(b) < 20:
        return False
    if re.search(r",\s+[a-zà-ëì-ÿÀ-Ÿ]{1,3}\s*$", b):
        return True
    words = b.split()
    if len(words) >= 12 and words[-1].isalpha() and len(words[-1]) <= 2:
        return True
    # Texto longo que termina em letra sem . ! ? (ex.: "... On va décortiquer" — corte de output)
    strip_b = b.rstrip(' "\'»«')
    if len(strip_b) > 88 and strip_b[-1].isalpha():
        if not re.search(r"[.!?…]['\"]?\s*$", strip_b):
            return True
    return False


def _marked_gancho_truncated(script: str) -> bool:
    if "[GANCHO]" not in (script or "").upper():
        return False
    bodies = _parse_marked_script_bodies(script)
    return _gancho_body_looks_truncated(bodies.get("[GANCHO]") or "")


_RX_CONTE_MARKER = r"\[(?:CONTEÚDO|CONTEUDO)\s+PRINCIPAL\]"


def _regex_tail_word_count(script: str) -> Optional[int]:
    """
    Conta palavras nos blocos após [GANCHO] por regex (robusto se o parser por split falhar).
    Devolve None se os marcadores essenciais não aparecem no formato esperado.
    """
    s = script or ""
    if "[GANCHO]" not in s.upper():
        return None
    if "[DESENVOLVIMENTO]" not in s.upper():
        return None
    dev_m = re.search(
        rf"\[DESENVOLVIMENTO\]\s*([\s\S]*?)(?={_RX_CONTE_MARKER})",
        s,
        re.I,
    )
    main_m = re.search(
        rf"{_RX_CONTE_MARKER}\s*([\s\S]*?)(?=\[FECHAMENTO\])",
        s,
        re.I,
    )
    fech_m = re.search(r"\[FECHAMENTO\]\s*([\s\S]*)", s, re.I)
    if not dev_m or not main_m:
        return None
    wd = len(dev_m.group(1).split())
    wm = len(main_m.group(1).split())
    wf = len((fech_m.group(1) if fech_m else "").split())
    return wd + wm + wf


def _marked_script_needs_completion_attempt(script: str, max_words: Optional[int]) -> bool:
    """True quando há gancho mas o resto do roteiro está anemicamente vazio (ex.: só [GANCHO] preenchido)."""
    if "[GANCHO]" not in (script or "").upper():
        return False
    tw = _regex_tail_word_count(script)
    if tw is not None and tw < 28:
        return True
    bodies = _parse_marked_script_bodies(script)
    gancho_w = len((bodies.get("[GANCHO]") or "").split())
    rest_w = sum(
        len((bodies.get(m) or "").split())
        for m in ("[DESENVOLVIMENTO]", "[CONTEÚDO PRINCIPAL]", "[FECHAMENTO]")
    )
    # Substantivo gancho existente + cauda vazia (parser)
    if gancho_w >= 8 and rest_w == 0:
        return True
    if gancho_w < 5:
        return False
    if rest_w == 0:
        return True
    if max_words and max_words >= 300:
        min_rest = max(45, int(max_words * 0.08))
        return rest_w < min_rest
    return False


def _pick_gancho_merge(original: str, completion: str) -> str:
    """Prefere o gancho da continuação se o original estiver truncado ou claramente mais curto."""
    bo_g = (original or "").strip()
    bc_g = (completion or "").strip()
    if not bc_g:
        return bo_g
    if not bo_g:
        return bc_g
    if _gancho_body_looks_truncated(bo_g):
        return bc_g
    if len(bc_g.split()) > len(bo_g.split()) + 8:
        return bc_g
    return bo_g


def _merge_marked_sections_from_completion(original: str, completion: str) -> str:
    """Preenche blocos vazios; substitui [GANCHO] se a continuação corrige truncagem ou é substancialmente maior."""
    bo = _parse_marked_script_bodies(original)
    bc = _parse_marked_script_bodies(completion)
    out = dict(bo)
    out["[GANCHO]"] = _pick_gancho_merge(bo.get("[GANCHO]") or "", bc.get("[GANCHO]") or "")
    for mk in ("[DESENVOLVIMENTO]", "[CONTEÚDO PRINCIPAL]", "[FECHAMENTO]"):
        o_txt = (bo.get(mk) or "").strip()
        c_txt = (bc.get(mk) or "").strip()
        if len(c_txt.split()) > len(o_txt.split()):
            out[mk] = c_txt
    return _rebuild_marked_script_from_bodies(out)


def _build_standalone_body_sections_prompt(
    *,
    language_instruction: str,
    modeling_block: str,
    niche: str,
    subniche: str,
    topic: Optional[str],
    idea_description: Optional[str],
    max_words: Optional[int],
    gancho_reference: str,
) -> str:
    """Prompt curto: só [DESENVOLVIMENTO]+[CONTEÚDO PRINCIPAL]+[FECHAMENTO] (evita modelo gastar tokens no gancho)."""
    mw = max_words or 800
    body_budget = max(int(mw * 0.88), mw - 60)
    return (
        f"{language_instruction}\n\n"
        + (f"{modeling_block}\n\n" if modeling_block else "")
        + "SAÍDA OBRIGATÓRIA: escreve APENAS estes três blocos (marcadores exatamente assim), "
        "sem repetir [GANCHO], sem introdução, sem markdown:\n\n"
        "[DESENVOLVIMENTO]\n"
        "(contexto e credibilidade — várias frases completas)\n\n"
        "[CONTEÚDO PRINCIPAL]\n"
        "(substância principal do vídeo — a maior parte das palavras)\n\n"
        "[FECHAMENTO]\n"
        "(síntese curta + CTA).\n\n"
        f"NICHO: {niche} / {subniche}\n"
        f"TÍTULO/TEMA: {topic or '—'}\n"
        f"DESCRIÇÃO: {idea_description or '—'}\n"
        f"Meta ~{body_budget} palavras no conjunto dos três blocos.\n\n"
        "CONTEXTO DO GANCHO JÁ GRAVADO (continua a partir daqui tematicamente; não copies nem repetas):\n---\n"
        f"{gancho_reference}\n---\n"
    )


def _build_marked_script_completion_prompt(
    *,
    language_instruction: str,
    modeling_block: str,
    word_limit_instruction: str,
    professional_extra: str,
    niche: str,
    subniche: str,
    topic: Optional[str],
    idea_description: Optional[str],
    duration_minutes: int,
    style: str,
    hook_style: Optional[str],
    raw_incomplete: str,
    max_words: Optional[int],
    gancho_truncated: bool = False,
    body_sections_empty: bool = False,
) -> str:
    mw = max_words or 800
    hook_template = HOOK_TEMPLATES.get(hook_style or "beneficio", "")
    defect_line = ""
    if body_sections_empty and gancho_truncated:
        defect_line = (
            "CORREÇÃO OBRIGATÓRIA: [GANCHO] está INCOMPLETO (cortado) e "
            "[DESENVOLVIMENTO]/[CONTEÚDO PRINCIPAL]/[FECHAMENTO] estão vazios — reescreve o [GANCHO] "
            "inteiro com frases completas e preenche os outros três blocos.\n"
        )
    elif gancho_truncated:
        defect_line = (
            "CORREÇÃO OBRIGATÓRIA: o [GANCHO] acaba no meio de uma ideia ou palavra — "
            "reescreve-o como gancho COMPLETO (frases fechadas); mantém ou melhora o resto dos blocos.\n"
        )
    elif body_sections_empty:
        defect_line = (
            "CORREÇÃO OBRIGATÓRIA: só existia texto em [GANCHO]; "
            "[DESENVOLVIMENTO], [CONTEÚDO PRINCIPAL] e [FECHAMENTO] estavam vazios — isso é INVÁLIDO.\n"
        )
    return (
        f"{language_instruction}\n\n"
        f"{RETENTION_COPYWRITER_RULES}\n"
        + (f"{modeling_block}\n" if modeling_block else "")
        + f"{word_limit_instruction}"
        + professional_extra
        + defect_line
        + "Use sempre os marcadores em português exatamente: "
        "[GANCHO] [DESENVOLVIMENTO] [CONTEÚDO PRINCIPAL] [FECHAMENTO]. "
        "Não inventes grafias alternativas (ex.: DESENVOLVEMENT).\n"
        f"ESTILO DE GANCHO (referência): {hook_style or 'beneficio'}. Template: {hook_template}\n"
        f"NICHO: {niche} / {subniche}. Duração: {duration_minutes} min. Estilo: {style}\n"
        f"Título/tema: {topic or '—'}\nDescrição: {idea_description or '—'}\n\n"
        "TAREFA: devolve o roteiro COMPLETO com os quatro blocos preenchidos com narração real. "
        "Se o [GANCHO] abaixo estiver cortado, substitui-o por uma versão integral. "
        f"Meta total ~{mw} palavras (maior peso em [CONTEÚDO PRINCIPAL]).\n\n"
        "Roteiro a corrigir / completar:\n---\n"
        f"{raw_incomplete}\n---\n"
    )


def enforce_max_words_preserving_script_markers(text: str, max_words: Optional[int]) -> str:
    """
    Aplica limite de palavras sem cortar com split() global no texto inteiro.

    O split+join antigo apagava [DESENVOLVIMENTO]…[FECHAMENTO] quando o [GANCHO]
    ultrapassava o limite (ex.: remodelar com limite 300).
    """
    if not max_words or max_words <= 0:
        return (text or "").strip()
    t = (text or "").strip()
    if not t:
        return t
    if "[GANCHO]" not in t.upper():
        words = t.split()
        if len(words) <= max_words:
            return t
        return " ".join(words[:max_words]).strip()

    bodies = _parse_marked_script_bodies(t)
    if sum(len((bodies[m] or "").split()) for m in _MARKERS_ORDER) == 0:
        words = t.split()
        return t if len(words) <= max_words else " ".join(words[:max_words]).strip()

    def _count_total() -> int:
        return sum(len((bodies[m] or "").split()) for m in _MARKERS_ORDER)

    total = _count_total()
    if total <= max_words:
        return _rebuild_marked_script_from_bodies(bodies)

    max_iters = total + 50
    it = 0
    while total > max_words and it < max_iters:
        it += 1
        max_len = -1
        candidates: List[str] = []
        for mk in _MARKERS_ORDER:
            w = (bodies[mk] or "").split()
            floor = _MIN_WORDS_FLOOR_MARKED.get(mk, 5)
            if len(w) > floor:
                if len(w) > max_len:
                    max_len = len(w)
                    candidates = [mk]
                elif len(w) == max_len:
                    candidates.append(mk)
        if not candidates:
            break
        mk_pick = min(candidates, key=lambda m: _TRIM_TIE_ORDER.get(m, 99))
        w = (bodies[mk_pick] or "").split()
        bodies[mk_pick] = " ".join(w[:-1]).strip()
        total = _count_total()

    return _rebuild_marked_script_from_bodies(bodies)


def _has_all_modeled_markers(text: str) -> bool:
    u = (text or "").upper()
    return (
        "[GANCHO]" in u
        and "[DESENVOLVIMENTO]" in u
        and ("[CONTEÚDO PRINCIPAL]" in u or "[CONTEUDO PRINCIPAL]" in u)
        and "[FECHAMENTO]" in u
    )


def ensure_modeled_script_markers(full_text: str, hook_hint: str = "") -> str:
    """
    Garante os 4 marcadores [GANCHO]…[FECHAMENTO] para exibição no Meu Lançamento.
    Usado quando o pipeline espelho (transcrição) devolve texto contínuo sem marcadores.
    """
    t = (full_text or "").strip()
    h0 = (hook_hint or "").strip()
    if not t:
        # Sem corpo mas com gancho/título: ainda monta os 4 blocos (evita script vazio na API/UI).
        if h0:
            return (
                f"[GANCHO]\n{h0}\n\n[DESENVOLVIMENTO]\n\n"
                f"[CONTEÚDO PRINCIPAL]\n\n[FECHAMENTO]\n"
            )
        return ""
    # Não retornar cedo só com [GANCHO] — senão some desenvolvimento/conteúdo/fechamento na UI.
    if _has_all_modeled_markers(t):
        return t
    h = (hook_hint or "").strip()
    body = t
    if h and len(h) > 15:
        low_h = h.lower()
        first_blk = body.split("\n\n")[0].strip() if "\n\n" in body else body.split("\n")[0].strip()
        low_first = first_blk.lower()
        if low_first.startswith(low_h[: min(80, len(low_h))]) or low_h[:60] in low_first:
            body = body[len(first_blk) :].lstrip("\n").strip()
    paras = [p.strip() for p in re.split(r"\n\s*\n+", body) if p.strip()]
    gancho = h or (paras[0] if paras else t[:500])
    if h:
        rest_paras = paras[:]
        if rest_paras and (rest_paras[0] == h or h in rest_paras[0] or rest_paras[0][: min(100, len(rest_paras[0]))] in h):
            rest_paras = rest_paras[1:]
    else:
        rest_paras = paras[1:] if len(paras) > 1 else []
    if not rest_paras:
        return (
            f"[GANCHO]\n{gancho}\n\n[DESENVOLVIMENTO]\n\n"
            f"[CONTEÚDO PRINCIPAL]\n\n[FECHAMENTO]\n"
        )
    k = len(rest_paras)
    if k == 1:
        dev, cont, fech = "", rest_paras[0], ""
    elif k == 2:
        dev, cont, fech = rest_paras[0], rest_paras[1], ""
    elif k == 3:
        dev, cont, fech = rest_paras[0], rest_paras[1], rest_paras[2]
    else:
        i1 = max(1, k // 3)
        i2 = max(i1 + 1, (2 * k) // 3)
        dev = "\n\n".join(rest_paras[:i1])
        cont = "\n\n".join(rest_paras[i1:i2])
        fech = "\n\n".join(rest_paras[i2:])
    return "\n\n".join(
        [
            f"[GANCHO]\n{gancho}",
            f"[DESENVOLVIMENTO]\n{dev}",
            f"[CONTEÚDO PRINCIPAL]\n{cont}",
            f"[FECHAMENTO]\n{fech}",
        ]
    ).strip()


def _parse_hook_and_script(raw_script: str) -> tuple:
    """Extrai hook e roteiro do texto (formato HOOK: ... ROTEIRO: ... ou fallback). Sanitiza HTML/markdown."""
    raw = (raw_script or "").strip()
    hook = ""
    script = raw
    if "[GANCHO]" in raw.upper():
        hook_txt = _extract_gancho_from_marked_script(raw)
        return _sanitize_text(hook_txt), _sanitize_text(raw)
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


# ---------------------------------------------------------------------------
# CTR Advisor
# ---------------------------------------------------------------------------

def _parse_ctr_json(content: str) -> dict:
    """Extrai JSON da resposta da LLM, removendo possíveis marcadores markdown."""
    text = content.strip()
    # Remove blocos ```json ... ``` ou ``` ... ```
    text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.I)
    text = re.sub(r"\s*```$", "", text)
    return json.loads(text.strip())  # noqa: S506


def _generate_short_thumb_options_fallback(
    llm_service,
    user_id: str,
    title: str,
    *,
    provider: Optional[str] = None,
    model: Optional[str] = None,
) -> Optional[list[str]]:
    """Gera 3 frases curtas (3-4 palavras) para overlay quando a IA não retornou short_thumb_options."""
    if not (title or "").strip():
        return None
    prompt = f"""Para este título de vídeo: "{title.strip()[:200]}"
Gere SOMENTE um JSON com exatamente 3 frases de 3 ou 4 palavras em MAIÚSCULAS, gatilhos de curiosidade para thumbnail (não use o título completo). Exemplo: ["O IMPACTO REAL", "VOCÊ NÃO SABIA", "MUDOU TUDO"].
Retorne apenas: {{"options": ["frase1", "frase2", "frase3"]}}"""
    try:
        result = llm_service.generate_content(
            user_id=user_id,
            prompt=prompt,
            request_type="ctr_advisor",
            max_tokens=150,
            temperature=0.5,
            provider=provider,
            model=model,
        )
        raw = result.get("content") or ""
        parsed = _parse_ctr_json(raw) if "{" in raw and "}" in raw else {}
        opts = parsed.get("options") if isinstance(parsed.get("options"), list) else None
        if opts and len(opts) >= 3:
            return [str(o).strip().upper()[:50] for o in opts[:3]]
        return None
    except Exception:
        return None


@router.post("/ctr-advisor", response_model=CTRAdvisorResponse)
def analyze_ctr(
    request_data: CTRAdvisorRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Analisa o potencial de clique (CTR) de um título de YouTube.
    Retorna pontuação, título melhorado e conceito de thumbnail.
    """
    try:
        llm_service = get_llm_service(db)

        reference_context = (
            f'\nVídeo de referência (molde): "{request_data.reference_video_title}"'
            if request_data.reference_video_title else ""
        )
        niche_ctx = request_data.niche + (f" / {request_data.subniche}" if request_data.subniche else "")

        prompt = f"""Você é um especialista em CTR (taxa de cliques) do YouTube.
Analise este título para o nicho "{niche_ctx}": "{request_data.title}"{reference_context}

OBRIGATÓRIO — FRASES PARA OVERLAY DA THUMBNAIL (3-4 palavras):
- O texto da thumbnail NUNCA é o título do vídeo. São GATILHOS DE CURIOSIDADE: 3 ou 4 palavras em MAIÚSCULAS.
- Você DEVE preencher "thumbnail_text" (a melhor opção) e "short_thumb_options" com EXATAMENTE 3 opções DIFERENTES, cada uma com 3-4 palavras, relacionadas ao tema do título. Exemplos de estilo: "VOCÊ NÃO SABIA!", "O SEGREDO", "NUNCA VISTO", "ERRO FATAL", "ISSO MUDA TUDO", "O IMPACTO REAL", "MUDOU TUDO".
- short_thumb_options é um array com 3 strings. Não pode vir vazio nem com menos de 3 itens.

Avalie e retorne SOMENTE um JSON válido com EXATAMENTE estas chaves (sem texto antes ou depois):
{{
  "score": <inteiro 0-100, nota geral de potencial viral>,
  "clarity": <inteiro 0-10>,
  "curiosity": <inteiro 0-10>,
  "emotion": <inteiro 0-10>,
  "improved_title": "<versão melhorada do título, máximo 65 caracteres>",
  "thumbnail_concept": "<descrição da cena visual central para a thumbnail, em inglês, sem texto na cena>",
  "thumbnail_text": "<melhor opção: 3 ou 4 palavras em MAIÚSCULAS, gatilho de curiosidade>",
  "short_thumb_options": ["<opção 1: 3-4 palavras>", "<opção 2: 3-4 palavras>", "<opção 3: 3-4 palavras>"],
  "feedback": "<1 parágrafo explicando pontos fortes e o que melhorar>"
}}

Exemplo de short_thumb_options para um título sobre aviões na cultura pop: ["O IMPACTO REAL", "VOCÊ NÃO SABIA", "MUDOU TUDO"]."""

        result = llm_service.generate_content(
            user_id=str(current_user.id),
            prompt=prompt,
            request_type="ctr_advisor",
            max_tokens=512,
            temperature=0.4,
            provider=request_data.provider,
            model=request_data.model,
        )

        try:
            data = _parse_ctr_json(result["content"])
        except Exception:
            # Fallback: retorna valores neutros se a LLM não retornou JSON válido
            data = {
                "score": 50, "clarity": 5, "curiosity": 5, "emotion": 5,
                "improved_title": request_data.title,
                "thumbnail_concept": "Elemento visual relacionado ao tema",
                "thumbnail_text": "VOCÊ NÃO SABIA!",
                "short_thumb_options": ["VOCÊ NÃO SABIA!", "O SEGREDO", "NUNCA VISTO"],
                "feedback": result["content"][:400],
            }

        # Clamp dimensões (0-10) e calcula o score final como média delas em 0-100
        data["clarity"]   = max(0, min(10,  int(data.get("clarity", 5))))
        data["curiosity"] = max(0, min(10,  int(data.get("curiosity", 5))))
        data["emotion"]   = max(0, min(10,  int(data.get("emotion", 5))))
        data["score"]     = round((data["clarity"] + data["curiosity"] + data["emotion"]) / 3.0 * 10)
        data["score"]     = max(0, min(100, data["score"]))

        # short_thumb_options: garantir 3 opções, cada uma com no máximo 4 palavras (gatilho curto)
        def _trim_to_max_words(s: str, max_w: int = 4) -> str:
            parts = (s or "").strip().upper().split()
            return " ".join(parts[:max_w]) if parts else "VOCÊ NÃO SABIA!"

        raw_opts = data.get("short_thumb_options")
        if isinstance(raw_opts, list) and len(raw_opts) >= 3:
            data["short_thumb_options"] = [_trim_to_max_words(str(o)) for o in raw_opts[:3]]
        else:
            # Fallback: gera 3 opções via LLM a partir do título para sempre exibir frases de 3-4 palavras
            fallback_title = data.get("improved_title") or request_data.title
            generated = _generate_short_thumb_options_fallback(
                llm_service,
                str(current_user.id),
                fallback_title,
                provider=request_data.provider,
                model=request_data.model,
            )
            if generated and len(generated) >= 3:
                data["short_thumb_options"] = [_trim_to_max_words(o) for o in generated[:3]]
            else:
                data["short_thumb_options"] = [
                    _trim_to_max_words(data.get("thumbnail_text", "VOCÊ NÃO SABIA!")),
                    "O SEGREDO",
                    "NUNCA VISTO",
                ]
        data["thumbnail_text"] = _trim_to_max_words(data.get("thumbnail_text", data["short_thumb_options"][0]))

        return CTRAdvisorResponse(**data)

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error analyzing CTR: {str(e)}"
        )


class TranslateRequest(BaseModel):
    """Tradução de texto para exibição (ex: título de vídeo EN -> PT-BR)."""
    text: str = Field(..., min_length=1, max_length=2000)
    target_lang: str = Field("pt-BR", pattern="^(pt-BR|en-US)$")


class TranslateResponse(BaseModel):
    translated: str


@router.post("/translate", response_model=TranslateResponse)
def translate_text_endpoint(
    body: TranslateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Traduz texto para o idioma alvo (pt-BR ou en-US). Usado para títulos de vídeos na gringa."""
    translated = translate_text_for_user(db, str(current_user.id), body.text, body.target_lang)
    return TranslateResponse(translated=translated)
