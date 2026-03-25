"""SEO Expert Service - Specialized in viral SEO extraction"""

import json
import logging
from typing import Dict, Any

from app.services.ai_service import AIService
from app.core.entities.seo_kit import SeoKit
from app.infrastructure.prompt_repository import SeoPrompts

logger = logging.getLogger(__name__)

class SeoExpertService:
    """Specialized service for extracting viral SEO elements from video content"""
    
    def __init__(self, ai_service: AIService):
        self.ai_service = ai_service
    
    async def analyze_video_content(self, text: str) -> SeoKit:
        """
        Analyze video content and extract viral SEO elements
        
        Args:
            text: Video script or raw transcription
            
        Returns:
            SeoKit: Complete SEO kit with viral elements
        """
        try:
            # Get specialized prompt
            prompt = SeoPrompts.get_seo_extraction_prompt(text)
            
            # Generate SEO analysis
            result = await self.ai_service.generate_json(
                prompt=prompt,
                temperature=0.3,
                max_tokens=2000
            )
            
            # Validate and create SEO kit
            return self._create_seo_kit_from_result(result)
            
        except Exception as e:
            logger.error(f"Error in SEO analysis: {e}")
            raise
    
    def _create_seo_kit_from_result(self, result: Dict[str, Any]) -> SeoKit:
        """Create SeoKit from AI result with validation"""
        try:
            # Extract and validate data
            primary_keyword = result.get("primary_keyword", "").strip()
            viral_titles = result.get("viral_titles", [])
            youtube_description = result.get("youtube_description", "").strip()
            tags = result.get("tags", "").strip()
            chapters = result.get("chapters", "").strip()
            hashtags = result.get("hashtags", [])
            
            # Apply Wealth-Building template if description is missing structure
            if not youtube_description or "you'll learn" not in youtube_description.lower():
                youtube_description = self._apply_wealth_building_template(
                    youtube_description, primary_keyword
                )
            
            # Ensure we have exactly 3 titles
            if len(viral_titles) < 3:
                # Generate fallback titles if needed
                viral_titles = self._generate_fallback_titles(primary_keyword)
            elif len(viral_titles) > 3:
                viral_titles = viral_titles[:3]
            
            # Ensure hashtags
            if not hashtags:
                hashtags = self._generate_hashtags(primary_keyword)
            
            return SeoKit(
                primary_keyword=primary_keyword,
                viral_titles=viral_titles,
                youtube_description=youtube_description,
                tags=tags,
                chapters=chapters,
                hashtags=hashtags
            )
            
        except Exception as e:
            logger.error(f"Error creating SEO kit: {e}")
            raise ValueError(f"Invalid SEO data format: {e}")
    
    def _apply_wealth_building_template(self, description: str, keyword: str) -> str:
        """Apply Wealth-Building template to description"""
        template = SeoPrompts.get_wealth_building_template()
        
        # If description is empty, create basic one
        if not description:
            description = f"In this comprehensive guide about {keyword}, we'll explore the key strategies and techniques you need to succeed."
        
        # Check if already has Wealth-Building structure
        if "you'll learn" in description.lower():
            return description
        
        # Add Wealth-Building intro
        return f"In this video, you'll learn:\n• How to master {keyword}\n• Key strategies for success\n• Common mistakes to avoid\n• Advanced techniques\n\n{description}\n\nComment below what you found most helpful and subscribe for more content like this!"
    
    def _generate_fallback_titles(self, keyword: str) -> list:
        """Generate fallback titles if AI fails"""
        return [
            f"The SHOCKING Truth About {keyword}",
            f"5 {keyword} Secrets You Need to Know",
            f"How to Master {keyword} (Complete Guide)"
        ]
    
    def _generate_hashtags(self, keyword: str) -> list:
        """Generate fallback hashtags"""
        keyword_clean = keyword.replace(" ", "").replace("-", "")
        return [
            f"#{keyword_clean}",
            f"#{keyword_clean}tips",
            f"#{keyword_clean}guide"
        ]
