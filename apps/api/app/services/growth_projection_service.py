"""
Serviço de projeção de crescimento para canais.
"""
from typing import Dict, Optional, Tuple
from datetime import datetime, timedelta
import numpy as np
from sklearn.linear_model import LinearRegression
from sqlalchemy.orm import Session

from app.repositories.channel_snapshot_repository import ChannelSnapshotRepository


class GrowthProjectionService:
    """Serviço para projeções de crescimento de canais."""
    
    def __init__(self, db: Session):
        self.db = db
        self.snapshot_repo = ChannelSnapshotRepository(db)
    
    def project_subscriber_milestone(
        self, 
        channel_id: str, 
        target_subs: int,
        days_history: int = 90
    ) -> Dict:
        """Projeta quando canal atingirá marco de inscritos."""
        try:
            # Buscar dados históricos
            snapshots = self.snapshot_repo.get_recent_snapshots(channel_id, days_history)
            
            if len(snapshots) < 7:
                return {
                    "error": "Dados insuficientes",
                    "message": f"Necessários 7+ dias, disponíveis: {len(snapshots)}"
                }
            
            # Preparar dados para regressão
            X = []
            y = []
            
            # Ordenar snapshots por data (mais antigo primeiro)
            sorted_snapshots = sorted(snapshots, key=lambda x: x.snapshot_date)
            most_recent = sorted_snapshots[-1]
            base_date = sorted_snapshots[0].snapshot_date
            
            for snapshot in sorted_snapshots:
                days_ago = (snapshot.snapshot_date - base_date).days
                X.append([days_ago])
                y.append(snapshot.sub_count or 0)
            
            # Ajustar modelo
            model = LinearRegression()
            model.fit(X, y)
            
            # Projeção
            current_subs = y[-1]  # Mais recente
            if current_subs >= target_subs:
                return {
                    "already_reached": True,
                    "current_subs": current_subs,
                    "target_subs": target_subs,
                    "projection_days": 0
                }
            
            # Calcular dias para atingir alvo
            daily_growth = model.coef_[0]
            if daily_growth <= 0:
                return {
                    "error": "Crescimento negativo/nulo",
                    "daily_growth": daily_growth
                }
            
            days_needed = (target_subs - current_subs) / daily_growth
            target_date = datetime.now() + timedelta(days=days_needed)
            
            # Calcular confiança baseada no R²
            confidence = max(0, min(100, model.score(X, y) * 100))
            
            return {
                "channel_id": channel_id,
                "current_subs": current_subs,
                "target_subs": target_subs,
                "projection_days": int(days_needed),
                "target_date": target_date.isoformat(),
                "daily_growth": daily_growth,
                "confidence": confidence,
                "data_points": len(snapshots),
                "r_squared": model.score(X, y)
            }
            
        except Exception as e:
            return {"error": str(e)}
    
    def project_views_growth(
        self, 
        channel_id: str, 
        days_ahead: int = 30,
        days_history: int = 90
    ) -> Dict:
        """Projeta crescimento de views."""
        try:
            snapshots = self.snapshot_repo.get_recent_snapshots(channel_id, days_history)
            
            if len(snapshots) < 7:
                return {"error": "Dados insuficientes"}
            
            # Preparar dados
            X = []
            y = []
            
            # Ordenar snapshots por data (mais antigo primeiro)
            sorted_snapshots = sorted(snapshots, key=lambda x: x.snapshot_date)
            base_date = sorted_snapshots[0].snapshot_date
            
            for snapshot in sorted_snapshots:
                days_ago = (snapshot.snapshot_date - base_date).days
                X.append([days_ago])
                y.append(snapshot.view_count or 0)
            
            # Modelo
            model = LinearRegression()
            model.fit(X, y)
            
            # Projeção
            current_views = y[-1]  # Mais recente
            future_views = model.predict([[days_ahead]])[0]
            projected_growth = future_views - current_views
            
            return {
                "channel_id": channel_id,
                "current_views": current_views,
                "projected_views": int(future_views),
                "days_ahead": days_ahead,
                "projected_growth": int(projected_growth),
                "daily_growth": model.coef_[0],
                "confidence": max(0, min(100, model.score(X, y) * 100))
            }
            
        except Exception as e:
            return {"error": str(e)}
