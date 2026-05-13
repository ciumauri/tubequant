"""
Utilitários para obter API key do YouTube configurada pelo usuário.
"""
import json
from typing import Literal, Optional, Tuple

from sqlalchemy.orm import Session
from app.models.user import User
from app.models.hybrid_config import HybridConfig
from app.models.channel import UserChannel


def get_user_youtube_api_key(db: Session, user: User) -> Optional[str]:
    """
    Obtém a API key do YouTube configurada pelo usuário no banco de dados.
    
    Args:
        db: Sessão do banco de dados
        user: Usuário autenticado
        
    Returns:
        API key do YouTube ou None se não configurada
    """
    try:
        # Buscar configuração do usuário
        config = db.query(HybridConfig).filter(
            HybridConfig.user_id == user.id
        ).first()
        
        if not config:
            return None
            
        # Parse do JSON da configuração
        config_data = json.loads(config.config_json)
        
        # Obter API key do YouTube se estiver habilitada
        youtube_config = config_data.get("youtube_api", {})
        if youtube_config.get("enabled", False):
            api_key = youtube_config.get("api_key")
            if api_key and len(api_key.strip()) >= 10:
                return api_key.strip()
                
        return None
        
    except Exception as e:
        # Em caso de erro, logar e retornar None
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Erro ao obter API key do usuário {user.id}: {e}")
        return None


def get_youtube_api_key_for_channel(db: Session, channel_id: str) -> Optional[str]:
    """
    Obtém uma API key do YouTube para uso ao processar um canal (ex.: worker de scrapers).
    Retorna a chave do primeiro usuário que rastreia o canal e tem a key configurada em
    Configuração de Dados Híbridos. Se nenhum tiver, retorna None (caller usa env/settings).
    """
    try:
        user_ids = [
            row[0] for row in db.query(UserChannel.user_id).filter(
                UserChannel.channel_id == channel_id
            ).distinct().all()
        ]
        for user_id in user_ids:
            config = db.query(HybridConfig).filter(HybridConfig.user_id == user_id).first()
            if not config:
                continue
            config_data = json.loads(config.config_json)
            youtube_config = config_data.get("youtube_api", {})
            if youtube_config.get("enabled", False):
                api_key = youtube_config.get("api_key")
                if api_key and len(api_key.strip()) >= 10:
                    return api_key.strip()
        return None
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Erro ao obter API key para canal {channel_id}: {e}")
        return None


def get_user_suno_api_key(db: Session, user: User) -> Optional[str]:
    """
    Obtém a API key da Suno configurada pelo usuário (BYOK) em Configuração de Dados Híbridos.
    Retorna None se não configurada ou desabilitada.
    """
    try:
        config = db.query(HybridConfig).filter(HybridConfig.user_id == user.id).first()
        if not config:
            return None
        config_data = json.loads(config.config_json)
        suno_config = config_data.get("suno_api", {})
        if suno_config.get("enabled", False):
            api_key = suno_config.get("api_key")
            if api_key and len(api_key.strip()) >= 10:
                return api_key.strip()
        return None
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.error("Erro ao obter API key Suno do usuário %s: %s", user.id, e)
        return None


def get_user_audio_config(db: Session, user: User) -> dict | None:
    """
    Obtém configuração de áudio (TTS) do usuário em Configuração de Dados Híbridos.
    Retorna dict com provider, credentials, voice_id, voice_settings ou None se não configurado.
    """
    try:
        config = db.query(HybridConfig).filter(HybridConfig.user_id == user.id).first()
        if not config:
            return None
        config_data = json.loads(config.config_json)
        audio_config = config_data.get("audio_api", {})
        if not audio_config.get("enabled", False):
            return None
        provider = (audio_config.get("provider") or "").strip().lower()
        if not provider:
            return None
        provider_config = audio_config.get("provider_config", {})
        credentials = dict(provider_config.get(provider) or {})
        # Kokoro não usa API key; credenciais podem ser só {"device": "cpu"} ou vazio.
        if provider != "kokoro" and not credentials:
            return None
        return {
            "provider": provider,
            "credentials": credentials,
            "voice_id": audio_config.get("voice_id"),
            "voice_settings": audio_config.get("voice_settings") or {},
        }
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.error("Erro ao obter config de áudio do usuário %s: %s", user.id, e)
        return None


def resolve_youtube_data_api_key_for_discovery(
    db: Session, user: User
) -> Tuple[str, Literal["user", "server"]]:
    """
    Chave Data API v3 para descoberta em tempo real (ex.: outliers), alinhada ao worker:

    1. Chave do utilizador em Dados Híbridos (BYOK YouTube), se ativa;
    2. Caso contrário, ``YOUTUBE_API_KEY`` / ``settings.youtube_api_key`` (mesmo fallback que
       ``fetch_channel_videos`` e o scraper quando não há chave de utilizador no canal).

    Returns:
        (api_key, origem) com origem ``"user"`` ou ``"server"``.

    Raises:
        ValueError: se nenhuma chave estiver disponível.
    """
    k = get_user_youtube_api_key(db, user)
    if k:
        return k, "user"
    from app.core.config import settings

    s = (settings.youtube_api_key or "").strip()
    if s and len(s) >= 10:
        return s, "server"
    raise ValueError(
        "Nenhuma chave YouTube Data API disponível. Defina YOUTUBE_API_KEY no servidor "
        "(quota partilhada com o worker/scraper) ou configure a chave em Configuração > Dados Híbridos."
    )


def validate_user_youtube_api_key(db: Session, user: User) -> str:
    """
    Valida e retorna a API key do YouTube do usuário.
    Lança exceção se não estiver configurada.
    
    Args:
        db: Sessão do banco de dados
        user: Usuário autenticado
        
    Returns:
        API key do YouTube
        
    Raises:
        ValueError: Se a API key não estiver configurada
    """
    api_key = get_user_youtube_api_key(db, user)
    
    if not api_key:
        raise ValueError(
            "API key do YouTube não configurada. "
            "Configure a API key em Configuração de Dados Híbridos."
        )
        
    return api_key
