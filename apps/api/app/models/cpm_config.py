"""
Modelos para configuração de CPM por nicho e país.
"""
from sqlalchemy import Column, String, Float, DateTime, Boolean, Text
from sqlalchemy.sql import func
from app.core.database import Base


class CPMConfig(Base):
    """Configuração de CPM por nicho e país. Nicho = segmento do sistema (não categoria YouTube)."""

    __tablename__ = "cpm_configs"

    id = Column(String, primary_key=True)  # Formato: "niche_pais" (ex: "financas_us")
    niche = Column(String, nullable=False, index=True)  # Nicho (ex: financas, tecnologia). Ver docs/CATEGORIA_VS_NICHO.md
    country_code = Column(String(2), nullable=False, index=True)  # ISO 3166-1 alpha-2
    cpm_min = Column(Float, nullable=False)  # CPM mínimo em USD
    cpm_max = Column(Float, nullable=False)  # CPM máximo em USD
    cpm_avg = Column(Float, nullable=False)  # CPM médio calculado
    is_active = Column(Boolean, default=True, nullable=False)
    source = Column(String, nullable=True)  # Fonte dos dados (ex: "socialblade", "internal")
    notes = Column(Text, nullable=True)  # Observações
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    def __repr__(self):
        return f"<CPMConfig {self.niche}_{self.country_code}: ${self.cpm_min}-${self.cpm_max}>"


class CountryInfo(Base):
    """Informações dos países para estimativas."""
    
    __tablename__ = "country_infos"

    country_code = Column(String(2), primary_key=True)  # ISO 3166-1 alpha-2
    country_name = Column(String, nullable=False)
    region = Column(String, nullable=True)  # América Latina, Europa, etc.
    economic_tier = Column(String, nullable=True)  # high, medium, low
    avg_cpm_multiplier = Column(Float, default=1.0)  # Multiplicador vs US
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    def __repr__(self):
        return f"<CountryInfo {self.country_code}: {self.country_name}>"
