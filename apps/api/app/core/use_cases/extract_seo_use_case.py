"""SEO Extraction Use Case - The Maestro of SEO extraction logic"""

import logging
from typing import Optional

from app.services.seo_expert_service import SeoExpertService
from app.core.entities.seo_kit import SeoKit
from app.schemas.seo_schema import SeoExtractionResponse

logger = logging.getLogger(__name__)

class ExtractSeoUseCase:
    """Use case for extracting SEO elements from video content"""
    
    def __init__(self, seo_service: SeoExpertService):
        self.seo_service = seo_service
    
    async def execute(self, video_text: str) -> SeoExtractionResponse:
        """
        Execute SEO extraction from video text
        
        Args:
            video_text: Raw video script or transcription
            
        Returns:
            SeoExtractionResponse: Structured SEO data
        """
        try:
            # 1. Basic text cleaning and validation
            cleaned_text = self._clean_text(video_text)
            
            # 2. Validate minimum content
            if len(cleaned_text) < 100:
                raise ValueError("Video text is too short for meaningful SEO extraction")
            
            # 3. Call specialized service for extraction
            seo_kit = await self.seo_service.analyze_video_content(cleaned_text)
            
            # 4. Convert to response format
            return self._convert_to_response(seo_kit)
            
        except Exception as e:
            logger.error(f"Error in SEO extraction use case: {e}")
            raise
    
    def _clean_text(self, text: str) -> str:
        """Clean and prepare text for SEO analysis"""
        if not text:
            return ""
        
        # Remove excessive whitespace
        text = " ".join(text.split())
        
        # Remove common transcription artifacts
        artifacts_to_remove = [
            "[MUSIC]",
            "[APPLAUSE]",
            "[LAUGHTER]",
            "(inaudible)",
            "(unclear)",
            "um", "uh", "like", "you know"
        ]
        
        for artifact in artifacts_to_remove:
            text = text.replace(artifact, "")
        
        return text.strip()
    
    def _convert_to_response(self, seo_kit: SeoKit) -> SeoExtractionResponse:
        """Convert SeoKit entity to response schema"""
        return SeoExtractionResponse(
            primary_keyword=seo_kit.primary_keyword,
            viral_titles=seo_kit.viral_titles,
            youtube_description=seo_kit.youtube_description,
            tags=seo_kit.tags,
            chapters=seo_kit.chapters,
            hashtags=seo_kit.hashtags
        )
