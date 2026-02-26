from sqlalchemy.orm import Session
from sqlalchemy import text
from datetime import datetime, timedelta
from typing import Any, Dict, Optional
import json
import logging

from app.services.youtube_resolve import get_channel_details
from app.models.channel import Channel

logger = logging.getLogger(__name__)


class YouTubeCacheService:
    def __init__(self, db: Session):
        self.db = db

    def get_cached_channel_data(self, channel_id: str, max_age_hours: int = 24) -> Optional[Dict[str, Any]]:
        """Busca dados cacheados do canal."""
        try:
            query = text("""
                SELECT data, created_at 
                FROM youtube_cache 
                WHERE channel_id = :channel_id 
                AND created_at > :cutoff_time
                ORDER BY created_at DESC 
                LIMIT 1
            """)
            
            cutoff_time = datetime.utcnow() - timedelta(hours=max_age_hours)
            
            result = self.db.execute(query, {
                "channel_id": channel_id,
                "cutoff_time": cutoff_time
            }).fetchone()
            
            if result:
                return json.loads(result[0])  # data column
            
            return None
            
        except Exception as e:
            logger.warning(f"Erro ao buscar cache do canal {channel_id}: {e}")
            return None

    def cache_channel_data(self, channel_id: str, data: Dict[str, Any]) -> None:
        """Salva dados do canal no cache."""
        try:
            # Verificar se já existe cache recente
            existing = self.get_cached_channel_data(channel_id, max_age_hours=1)
            
            if existing:
                # Atualizar registro existente
                query = text("""
                    UPDATE youtube_cache 
                    SET data = :data, created_at = :created_at
                    WHERE channel_id = :channel_id
                """)
            else:
                # Inserir novo registro
                query = text("""
                    INSERT INTO youtube_cache (channel_id, data, created_at)
                    VALUES (:channel_id, :data, :created_at)
                """)
            
            self.db.execute(query, {
                "channel_id": channel_id,
                "data": json.dumps(data),
                "created_at": datetime.utcnow()
            })
            
            self.db.commit()
            
        except Exception as e:
            logger.error(f"Erro ao salvar cache do canal {channel_id}: {e}")
            self.db.rollback()

    def get_or_fetch_channel_data(
        self, channel_id: str, force_refresh: bool = False, api_key: Optional[str] = None
    ) -> Dict[str, Any]:
        """Busca dados do canal, usando cache ou fazendo requisição ao YouTube.
        api_key: opcional; quando passada (ex.: key do usuário em Configuração de Dados Híbridos), usa em vez da global.
        """
        # Tentar buscar do cache primeiro (a menos que force_refresh=True)
        if not force_refresh:
            cached_data = self.get_cached_channel_data(channel_id)
            if cached_data:
                logger.info(f"Usando dados cacheados para canal {channel_id}")
                return cached_data
        
        # Se não tem cache ou force_refresh, buscar do YouTube
        try:
            logger.info(f"Buscando dados do YouTube para canal {channel_id}")
            youtube_data = get_channel_details(channel_id, api_key=api_key)
            
            # Salvar no cache
            self.cache_channel_data(channel_id, youtube_data)
            
            return youtube_data
            
        except Exception as e:
            logger.error(f"Erro ao buscar dados do YouTube para canal {channel_id}: {e}")
            
            # Se falhou a requisição, tentar usar cache mais antigo
            if not force_refresh:
                old_cached_data = self.get_cached_channel_data(channel_id, max_age_hours=168)  # 7 dias
                if old_cached_data:
                    logger.warning(f"Usando cache antigo (7 dias) para canal {channel_id} devido a falha na API")
                    return old_cached_data
            
            # Sem cache antigo: re-lançar para o chamador exibir o erro real (ex.: API key não configurada)
            raise

    def update_channel_from_cache(self, channel_id: str) -> Optional[Channel]:
        """Atualiza canal no banco usando dados do cache."""
        try:
            cached_data = self.get_or_fetch_channel_data(channel_id)
            
            if not cached_data:
                return None
            
            # Buscar canal no banco
            channel = self.db.query(Channel).filter(Channel.id == channel_id).first()
            
            if not channel:
                return None
            
            # Atualizar campos do canal com dados do cache
            channel.title = cached_data.get("title", channel.title)
            channel.thumbnail_url = cached_data.get("thumbnail_url", channel.thumbnail_url)
            channel.custom_url = cached_data.get("custom_url", channel.custom_url)
            channel.sub_count = cached_data.get("sub_count", channel.sub_count)
            channel.view_count = cached_data.get("view_count", channel.view_count)
            channel.video_count = cached_data.get("video_count", channel.video_count)
            channel.last_updated = datetime.utcnow()
            
            self.db.commit()
            
            logger.info(f"Canal {channel_id} atualizado com dados do cache")
            return channel
            
        except Exception as e:
            logger.error(f"Erro ao atualizar canal {channel_id} do cache: {e}")
            self.db.rollback()
            return None

    def cleanup_old_cache(self, max_age_days: int = 30) -> int:
        """Remove entradas antigas do cache."""
        try:
            cutoff_time = datetime.utcnow() - timedelta(days=max_age_days)
            
            query = text("""
                DELETE FROM youtube_cache 
                WHERE created_at < :cutoff_time
            """)
            
            result = self.db.execute(query, {"cutoff_time": cutoff_time})
            deleted_count = result.rowcount
            
            self.db.commit()
            
            logger.info(f"Limpeza de cache: {deleted_count} entradas removidas")
            return deleted_count
            
        except Exception as e:
            logger.error(f"Erro na limpeza de cache: {e}")
            self.db.rollback()
            return 0

    def get_cache_stats(self) -> Dict[str, Any]:
        """Retorna estatísticas do cache."""
        try:
            query = text("""
                SELECT 
                    COUNT(*) as total_entries,
                    COUNT(CASE WHEN created_at > :recent_cutoff THEN 1 END) as recent_entries,
                    COUNT(CASE WHEN created_at <= :recent_cutoff THEN 1 END) as old_entries,
                    MIN(created_at) as oldest_entry,
                    MAX(created_at) as newest_entry
                FROM youtube_cache
            """)
            
            recent_cutoff = datetime.utcnow() - timedelta(hours=24)
            
            result = self.db.execute(query, {"recent_cutoff": recent_cutoff}).fetchone()
            
            return {
                "total_entries": result[0] if result else 0,
                "recent_entries": result[1] if result else 0,
                "old_entries": result[2] if result else 0,
                "oldest_entry": result[3].isoformat() if result and result[3] else None,
                "newest_entry": result[4].isoformat() if result and result[4] else None,
            }
            
        except Exception as e:
            logger.error(f"Erro ao buscar estatísticas do cache: {e}")
            return {}
