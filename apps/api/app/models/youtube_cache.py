from sqlalchemy import Column, String, DateTime, Text, Integer
from sqlalchemy.sql import func
from app.core.database import Base


class YouTubeCache(Base):
    __tablename__ = "youtube_cache"
    
    channel_id = Column(String(255), primary_key=True, index=True)
    data = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=func.now())
    
    def __repr__(self):
        return f"<YouTubeCache(channel_id='{self.channel_id}', created_at='{self.created_at}')>"
