"""SEO Result Model - Store extracted SEO data"""

from sqlalchemy import Column, String, Text, DateTime, Boolean, JSON
from sqlalchemy.dialects.postgresql import UUID
from app.core.database import Base
import uuid

class SeoResult(Base):
    """Store SEO extraction results"""
    __tablename__ = "seo_results"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    video_text = Column(Text, nullable=False)
    primary_keyword = Column(String(200), nullable=False)
    viral_titles = Column(JSON, nullable=False)  # List of strings
    youtube_description = Column(Text, nullable=False)
    tags = Column(Text, nullable=False)
    chapters = Column(Text, nullable=False)
    hashtags = Column(JSON, nullable=False)  # List of strings
    generation_method = Column(String(50), nullable=False)
    success = Column(Boolean, nullable=False, default=False)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default="now()")
    
    def __repr__(self):
        return f"<SeoResult(id={self.id}, keyword={self.primary_keyword}, success={self.success})>"
