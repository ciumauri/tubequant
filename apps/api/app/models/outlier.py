from sqlalchemy import Column, Integer, String, Text, DateTime, Float
from datetime import datetime
from app.core.database import Base


class OutlierPattern(Base):
    __tablename__ = "outlier_patterns"
    
    id = Column(Integer, primary_key=True)
    video_id = Column(String(255), unique=True, nullable=False)
    niche_original = Column(String(100), nullable=False)
    # Esqueleto neutralizado com placeholders {{CONCEITO}}, {{ITEM}}, etc.
    structure_neutral = Column(Text, nullable=False)
    # Fluxo lógico em JSON: [HOOK, PROBLEM, PROOF, CTA]
    logical_flow = Column(String(1000))
    word_count = Column(Integer, nullable=False)
    # Score de performance (views/likes) para priorizar padrões de sucesso
    performance_score = Column(Float, default=0.0)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f"<OutlierPattern(video_id='{self.video_id}', niche='{self.niche_original}')>"
