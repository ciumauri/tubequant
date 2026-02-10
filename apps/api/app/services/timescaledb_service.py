"""
Serviço para gerenciamento de TimescaleDB (extensão PostgreSQL para séries temporais).
"""
import os
import logging
from typing import List, Dict, Optional, Tuple
from datetime import datetime, timedelta
from sqlalchemy import text, func
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


class TimescaleDBService:
    """Serviço para operações com TimescaleDB."""
    
    def __init__(self, db: Session):
        self.db = db
        self.enabled = os.getenv('ENABLE_TIMESCALEDB', '').lower() == 'true'
        
        if self.enabled:
            self._initialize_timescaledb()
    
    def _initialize_timescaledb(self):
        """Inicializa TimescaleDB se disponível."""
        try:
            # Verificar se TimescaleDB está instalado
            result = self.db.execute(text("SELECT 1 FROM pg_extension WHERE extname = 'timescaledb'")).scalar()
            
            if not result:
                logger.warning("TimescaleDB não está instalado. Usando PostgreSQL padrão.")
                self.enabled = False
                return
            
            logger.info("TimescaleDB detectado e habilitado")
            
            # Criar hypertables se necessário
            self._create_hypertables()
            
        except Exception as e:
            logger.error(f"Erro ao inicializar TimescaleDB: {e}")
            self.enabled = False
    
    def _create_hypertables(self):
        """Cria hypertables para séries temporais."""
        try:
            # Converter metrics_history para hypertable
            self.db.execute(text("""
                DO $$
                BEGIN
                    IF NOT EXISTS (
                        SELECT 1 FROM timescaledb_information.hypertables 
                        WHERE hypertable_name = 'metrics_history'
                    ) THEN
                        PERFORM create_hypertable('metrics_history', 'collected_at');
                    END IF;
                END $$;
            """))
            
            # Converter channel_metrics_snapshots para hypertable
            self.db.execute(text("""
                DO $$
                BEGIN
                    IF NOT EXISTS (
                        SELECT 1 FROM timescaledb_information.hypertables 
                        WHERE hypertable_name = 'channel_metrics_snapshots'
                    ) THEN
                        PERFORM create_hypertable('channel_metrics_snapshots', 'snapshot_date');
                    END IF;
                END $$;
            """))
            
            self.db.commit()
            logger.info("Hypertables criadas/verificadas com sucesso")
            
        except Exception as e:
            logger.error(f"Erro ao criar hypertables: {e}")
            self.db.rollback()
    
    def create_continuous_aggregates(self):
        """Cria continuous aggregates para queries otimizadas."""
        if not self.enabled:
            return False
        
        try:
            # Aggregate diário de views por vídeo
            self.db.execute(text("""
                CREATE MATERIALIZED VIEW IF NOT EXISTS video_daily_stats
                WITH (timescaledb.continuous) AS
                SELECT 
                    video_id,
                    time_bucket('1 day', collected_at) AS day,
                    SUM(view_count) as total_views,
                    AVG(view_count) as avg_views,
                    MIN(view_count) as min_views,
                    MAX(view_count) as max_views,
                    COUNT(*) as data_points
                FROM metrics_history
                GROUP BY video_id, time_bucket('1 day', collected_at);
            """))
            
            # Aggregate semanal de métricas de canal
            self.db.execute(text("""
                CREATE MATERIALIZED VIEW IF NOT EXISTS channel_weekly_stats
                WITH (timescaledb.continuous) AS
                SELECT 
                    channel_id,
                    time_bucket('1 week', snapshot_date) AS week,
                    SUM(view_count) as total_views,
                    SUM(sub_count) as total_subs,
                    AVG(view_count) as avg_views,
                    AVG(sub_count) as avg_subs,
                    MAX(sub_count) as peak_subs,
                    COUNT(*) as snapshots_count
                FROM channel_metrics_snapshots
                GROUP BY channel_id, time_bucket('1 week', snapshot_date);
            """))
            
            # Configurar refresh policies
            self.db.execute(text("""
                SELECT add_continuous_aggregate_policy('video_daily_stats', 
                    start_offset => INTERVAL '1 month',
                    end_offset => INTERVAL '1 hour',
                    schedule_interval => INTERVAL '1 hour');
            """))
            
            self.db.execute(text("""
                SELECT add_continuous_aggregate_policy('channel_weekly_stats',
                    start_offset => INTERVAL '3 months',
                    end_offset => INTERVAL '1 day',
                    schedule_interval => INTERVAL '1 day');
            """))
            
            self.db.commit()
            logger.info("Continuous aggregates criados com sucesso")
            return True
            
        except Exception as e:
            logger.error(f"Erro ao criar continuous aggregates: {e}")
            self.db.rollback()
            return False
    
    def get_time_series_data(
        self,
        table_name: str,
        time_column: str,
        filters: Dict = None,
        time_range: Tuple[datetime, datetime] = None,
        aggregation: str = None,
        interval: str = None
    ) -> List[Dict]:
        """
        Busca dados de séries temporais com otimizações TimescaleDB.
        
        Args:
            table_name: Nome da tabela
            time_column: Coluna de tempo
            filters: Filtros adicionais
            time_range: Intervalo de tempo (start, end)
            aggregation: Tipo de agregação (SUM, AVG, MIN, MAX)
            interval: Intervalo de tempo bucket (1 hour, 1 day, 1 week)
        """
        if not self.enabled:
            logger.warning("TimescaleDB não habilitado, usando query padrão")
            return self._standard_time_series_query(table_name, time_column, filters, time_range)
        
        try:
            # Construir query com time_bucket se aggregation for especificado
            if aggregation and interval:
                query = f"""
                    SELECT 
                        time_bucket('{interval}', {time_column}) AS time_bucket,
                        {aggregation}(view_count) as aggregated_views,
                        COUNT(*) as data_points
                    FROM {table_name}
                """
            else:
                query = f"""
                    SELECT *
                    FROM {table_name}
                """
            
            # Adicionar filtros
            where_clauses = []
            if filters:
                for column, value in filters.items():
                    where_clauses.append(f"{column} = :{column}")
            
            if time_range:
                where_clauses.append(f"{time_column} BETWEEN :start_time AND :end_time")
            
            if where_clauses:
                query += " WHERE " + " AND ".join(where_clauses)
            
            # Adicionar GROUP BY para agregações
            if aggregation and interval:
                query += f" GROUP BY time_bucket('{interval}', {time_column})"
                query += " ORDER BY time_bucket"
            
            # Preparar parâmetros
            params = {}
            if filters:
                params.update(filters)
            if time_range:
                params['start_time'] = time_range[0]
                params['end_time'] = time_range[1]
            
            result = self.db.execute(text(query), params)
            return [dict(row) for row in result]
            
        except Exception as e:
            logger.error(f"Erro em query TimescaleDB: {e}")
            return self._standard_time_series_query(table_name, time_column, filters, time_range)
    
    def _standard_time_series_query(
        self,
        table_name: str,
        time_column: str,
        filters: Dict = None,
        time_range: Tuple[datetime, datetime] = None
    ) -> List[Dict]:
        """Query padrão PostgreSQL quando TimescaleDB não está disponível."""
        try:
            query = f"SELECT * FROM {table_name}"
            where_clauses = []
            params = {}
            
            if filters:
                for column, value in filters.items():
                    where_clauses.append(f"{column} = :{column}")
                    params[column] = value
            
            if time_range:
                where_clauses.append(f"{time_column} BETWEEN :start_time AND :end_time")
                params['start_time'] = time_range[0]
                params['end_time'] = time_range[1]
            
            if where_clauses:
                query += " WHERE " + " AND ".join(where_clauses)
            
            query += f" ORDER BY {time_column}"
            
            result = self.db.execute(text(query), params)
            return [dict(row) for row in result]
            
        except Exception as e:
            logger.error(f"Erro em query padrão: {e}")
            return []
    
    def get_video_performance_analysis(
        self,
        video_id: str,
        days: int = 30
    ) -> Dict:
        """Análise de performance de vídeo usando TimescaleDB."""
        end_time = datetime.utcnow()
        start_time = end_time - timedelta(days=days)
        
        if self.enabled:
            # Usar continuous aggregate se disponível
            try:
                query = """
                    SELECT 
                        day,
                        total_views,
                        data_points,
                        LAG(total_views) OVER (ORDER BY day) as prev_views,
                        total_views - LAG(total_views) OVER (ORDER BY day) as daily_growth
                    FROM video_daily_stats
                    WHERE video_id = :video_id 
                        AND day >= :start_time 
                        AND day <= :end_time
                    ORDER BY day
                """
                
                result = self.db.execute(text(query), {
                    'video_id': video_id,
                    'start_time': start_time,
                    'end_time': end_time
                })
                
                data = [dict(row) for row in result]
                
                if data:
                    return {
                        'video_id': video_id,
                        'period_days': days,
                        'data_points': len(data),
                        'total_growth': data[-1]['total_views'] - data[0]['total_views'] if len(data) > 1 else 0,
                        'avg_daily_growth': sum(d.get('daily_growth', 0) or 0 for d in data) / len(data),
                        'max_daily_growth': max(d.get('daily_growth', 0) or 0 for d in data),
                        'data': data
                    }
                    
            except Exception as e:
                logger.warning(f"Continuous aggregate não disponível, usando query padrão: {e}")
        
        # Fallback para query padrão
        data = self.get_time_series_data(
            'metrics_history',
            'collected_at',
            {'video_id': video_id},
            (start_time, end_time)
        )
        
        if not data:
            return {'error': 'Dados não encontrados'}
        
        # Calcular métricas
        views_data = [d['view_count'] for d in data]
        growth_rates = []
        
        for i in range(1, len(views_data)):
            if views_data[i-1] > 0:
                growth_rate = ((views_data[i] - views_data[i-1]) / views_data[i-1]) * 100
                growth_rates.append(growth_rate)
        
        return {
            'video_id': video_id,
            'period_days': days,
            'data_points': len(data),
            'total_growth': views_data[-1] - views_data[0] if len(views_data) > 1 else 0,
            'avg_daily_growth': sum(growth_rates) / len(growth_rates) if growth_rates else 0,
            'max_daily_growth': max(growth_rates) if growth_rates else 0,
            'data': data
        }
    
    def get_channel_growth_trends(
        self,
        channel_id: str,
        months: int = 6
    ) -> Dict:
        """Análise de tendências de crescimento do canal."""
        end_time = datetime.utcnow()
        start_time = end_time - timedelta(days=months * 30)
        
        if self.enabled:
            # Usar continuous aggregate semanal
            try:
                query = """
                    SELECT 
                        week,
                        total_subs,
                        total_views,
                        LAG(total_subs) OVER (ORDER BY week) as prev_subs,
                        total_subs - LAG(total_subs) OVER (ORDER BY week) as weekly_sub_growth,
                        total_views - LAG(total_views) OVER (ORDER BY week) as weekly_view_growth
                    FROM channel_weekly_stats
                    WHERE channel_id = :channel_id 
                        AND week >= :start_time 
                        AND week <= :end_time
                    ORDER BY week
                """
                
                result = self.db.execute(text(query), {
                    'channel_id': channel_id,
                    'start_time': start_time,
                    'end_time': end_time
                })
                
                data = [dict(row) for row in result]
                
                if data:
                    weekly_sub_growth = [d.get('weekly_sub_growth', 0) or 0 for d in data]
                    weekly_view_growth = [d.get('weekly_view_growth', 0) or 0 for d in data]
                    
                    return {
                        'channel_id': channel_id,
                        'period_months': months,
                        'data_points': len(data),
                        'total_sub_growth': sum(weekly_sub_growth),
                        'total_view_growth': sum(weekly_view_growth),
                        'avg_weekly_sub_growth': sum(weekly_sub_growth) / len(weekly_sub_growth),
                        'avg_weekly_view_growth': sum(weekly_view_growth) / len(weekly_view_growth),
                        'max_weekly_sub_growth': max(weekly_sub_growth),
                        'max_weekly_view_growth': max(weekly_view_growth),
                        'data': data
                    }
                    
            except Exception as e:
                logger.warning(f"Continuous aggregate semanal não disponível: {e}")
        
        # Fallback para query padrão
        data = self.get_time_series_data(
            'channel_metrics_snapshots',
            'snapshot_date',
            {'channel_id': channel_id},
            (start_time, end_time)
        )
        
        if not data:
            return {'error': 'Dados não encontrados'}
        
        # Calcular tendências
        sub_growth = []
        view_growth = []
        
        for i in range(1, len(data)):
            if data[i-1]['sub_count'] and data[i]['sub_count']:
                sub_growth.append(data[i]['sub_count'] - data[i-1]['sub_count'])
            if data[i-1]['view_count'] and data[i]['view_count']:
                view_growth.append(data[i]['view_count'] - data[i-1]['view_count'])
        
        return {
            'channel_id': channel_id,
            'period_months': months,
            'data_points': len(data),
            'total_sub_growth': sum(sub_growth),
            'total_view_growth': sum(view_growth),
            'avg_weekly_sub_growth': sum(sub_growth) / len(sub_growth) if sub_growth else 0,
            'avg_weekly_view_growth': sum(view_growth) / len(view_growth) if view_growth else 0,
            'max_weekly_sub_growth': max(sub_growth) if sub_growth else 0,
            'max_weekly_view_growth': max(view_growth) if view_growth else 0,
            'data': data
        }
    
    def get_database_info(self) -> Dict:
        """Retorna informações sobre o banco de dados."""
        try:
            # Verificar versão do PostgreSQL
            pg_version = self.db.execute(text("SELECT version()")).scalar()
            
            info = {
                'postgresql_version': pg_version,
                'timescaledb_enabled': self.enabled,
                'timescaledb_version': None,
                'hypertables': [],
                'continuous_aggregates': []
            }
            
            if self.enabled:
                # Versão do TimescaleDB
                try:
                    ts_version = self.db.execute(text("SELECT extversion FROM pg_extension WHERE extname = 'timescaledb'")).scalar()
                    info['timescaledb_version'] = ts_version
                except:
                    pass
                
                # Listar hypertables
                try:
                    hypertables = self.db.execute(text("""
                        SELECT hypertable_name, num_dimensions, associated_schema_name
                        FROM timescaledb_information.hypertables
                    """))
                    info['hypertables'] = [dict(row) for row in hypertables]
                except:
                    pass
                
                # Listar continuous aggregates
                try:
                    aggregates = self.db.execute(text("""
                        SELECT view_name, view_definition 
                        FROM timescaledb_information.continuous_aggregates
                    """))
                    info['continuous_aggregates'] = [dict(row) for row in aggregates]
                except:
                    pass
            
            return info
            
        except Exception as e:
            logger.error(f"Erro ao obter informações do banco: {e}")
            return {'error': str(e)}
