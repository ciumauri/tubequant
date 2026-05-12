"""SEO Expert Service - Specialized in viral SEO extraction"""

import json
import logging
from typing import Any, Dict, Optional

from app.services.llm_ai_service import LLMService
from app.core.entities.seo_kit import SeoKit
from app.infrastructure.prompt_repository import SeoPrompts
from app.services.seo_chapters_normalize import (
    estimate_duration_seconds_from_script,
    normalize_chapters_for_video_duration,
)
from app.services.seo_script_fallback import build_script_fallback_seo_kit

logger = logging.getLogger(__name__)


class SeoExpertService:
    """Specialized service for extracting viral SEO elements from video content"""

    def __init__(self, ai_service: LLMService):
        self.ai_service = ai_service

    async def analyze_video_content(
        self,
        text: str,
        video_duration_seconds: Optional[float] = None,
    ) -> SeoKit:
        """
        Analyze video content and extract viral SEO elements.

        Args:
            text: Video script or raw transcription
            video_duration_seconds: When set, chapter timestamps are clamped/scaled to this length.

        Returns:
            SeoKit: Complete SEO kit with viral elements
        """
        prompt = SeoPrompts.get_seo_extraction_prompt(
            text, video_duration_seconds=video_duration_seconds
        )

        try:
            result = await self.ai_service.generate_json(
                prompt=prompt,
                temperature=0.3,
                max_tokens=1200,
            )
        except Exception as e:
            logger.warning("SEO LLM generate_json failed; using script fallback: %s", e)
            return build_script_fallback_seo_kit(text, video_duration_seconds)

        try:
            return self._create_seo_kit_from_result(
                result,
                script_text=text,
                video_duration_seconds=video_duration_seconds,
            )
        except Exception as e:
            logger.warning("SEO kit from LLM invalid; using script fallback: %s", e)
            return build_script_fallback_seo_kit(text, video_duration_seconds)

    def _create_seo_kit_from_result(
        self,
        result: Dict[str, Any],
        script_text: str = "",
        video_duration_seconds: Optional[float] = None,
    ) -> SeoKit:
        """Create SeoKit from AI result with validation"""
        try:
            primary_keyword = result.get("primary_keyword", "").strip()
            viral_titles = result.get("viral_titles", [])
            youtube_description = result.get("youtube_description", "").strip()
            tags = result.get("tags", "").strip()
            chapters = result.get("chapters", "").strip()
            hashtags = result.get("hashtags", [])

            if not youtube_description or "you'll learn" not in youtube_description.lower():
                youtube_description = self._apply_wealth_building_template(
                    youtube_description, primary_keyword
                )

            if len(viral_titles) < 3:
                viral_titles = self._generate_fallback_titles(primary_keyword)
            elif len(viral_titles) > 3:
                viral_titles = viral_titles[:3]

            if not hashtags:
                hashtags = self._generate_hashtags(primary_keyword)

            effective_duration: Optional[float] = None
            if video_duration_seconds is not None and video_duration_seconds > 0:
                effective_duration = float(video_duration_seconds)
            if effective_duration is None or effective_duration <= 0:
                effective_duration = estimate_duration_seconds_from_script(script_text)
            chapters = normalize_chapters_for_video_duration(chapters, float(effective_duration))

            return SeoKit(
                primary_keyword=primary_keyword,
                viral_titles=viral_titles,
                youtube_description=youtube_description,
                tags=tags,
                chapters=chapters,
                hashtags=hashtags,
                extraction_source="ai",
            )

        except Exception as e:
            logger.error(f"Error creating SEO kit: {e}")
            raise ValueError(f"Invalid SEO data format: {e}")

    def _apply_wealth_building_template(self, description: str, keyword: str) -> str:
        """Apply Wealth-Building template to description"""
        if not description:
            description = f"In this comprehensive guide about {keyword}, we'll explore the key strategies and techniques you need to succeed."

        if "you'll learn" in description.lower():
            return description

        return f"In this video, you'll learn:\n• How to master {keyword}\n• Key strategies for success\n• Common mistakes to avoid\n• Advanced techniques\n\n{description}\n\nComment below what you found most helpful and subscribe for more content like this!"

    def _generate_fallback_titles(self, keyword: str) -> list:
        """Generate fallback titles if AI fails"""
        return [
            f"The SHOCKING Truth About {keyword}",
            f"5 {keyword} Secrets You Need to Know",
            f"How to Master {keyword} (Complete Guide)",
        ]

    def _generate_hashtags(self, keyword: str) -> list:
        """Generate fallback hashtags"""
        keyword_clean = keyword.replace(" ", "").replace("-", "")
        return [
            f"#{keyword_clean}",
            f"#{keyword_clean}tips",
            f"#{keyword_clean}guide",
        ]
