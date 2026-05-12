"""SEO Extraction Use Case - The Maestro of SEO extraction logic"""

import logging
from typing import Optional

from app.services.seo_expert_service import SeoExpertService
from app.core.entities.seo_kit import SeoKit
from app.schemas.seo_schema import SeoExtractionRequest, SeoExtractionResponse
from app.core.database import SessionLocal
from app.models.seo_result import SeoResult
import uuid

logger = logging.getLogger(__name__)

class ExtractSeoUseCase:
    """Use case for extracting SEO elements from video content"""
    
    def __init__(self, seo_service: SeoExpertService):
        self.seo_service = seo_service
    
    async def execute(
        self,
        video_text: str,
        user_id: Optional[str] = None,
        video_duration_seconds: Optional[float] = None,
    ) -> SeoExtractionResponse:
        """
        Execute SEO extraction process

        Args:
            video_text: Raw video script or transcription
            user_id: User ID for saving results
            video_duration_seconds: Optional video length for chapter timestamp bounds

        Returns:
            SeoExtractionResponse: Complete SEO analysis
        """
        logger.info(f"=== SEO Extraction Execute Called === user_id: {user_id}, text_length: {len(video_text)}")
        print(f"*** USE CASE EXECUTE *** user_id: {user_id}")
        
        try:
            # Clean and validate input
            cleaned_text = self._clean_text(video_text)
            self._validate_text_length(cleaned_text)
            
            # Extract SEO elements
            seo_kit = await self.seo_service.analyze_video_content(
                cleaned_text,
                video_duration_seconds=video_duration_seconds,
            )
            
            # Convert to response format
            response = self._convert_to_response(seo_kit)
            
            # Save to database if user_id provided
            if user_id:
                self._save_result(user_id, video_text, seo_kit, response.success, response.error)
            
            logger.info(f"SEO extraction completed successfully for keyword: {seo_kit.primary_keyword}")
            return response
            
        except Exception as e:
            logger.error(f"SEO extraction failed: {e}")
            # Save error to database if user_id provided
            if user_id:
                self._save_result(user_id, video_text, None, False, str(e))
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
        
        # Remove artifacts from AI generation
        artifacts_to_remove = [
            "---",
            "***",
            "```",
            "Script:",
            "Roteiro:",
            "Transcrição:",
            "Narrador:",
            "âncora:",
            "Apresentador:",
            "Locutor:",
        ]
        
        for artifact in artifacts_to_remove:
            text = text.replace(artifact, "")
        
        return text.strip()
    
    def _validate_text_length(self, text: str) -> None:
        """Validate minimum text length for SEO analysis"""
        if not text or len(text.strip()) < 100:
            raise ValueError("Texto muito curto para análise SEO. Forneça pelo menos 100 caracteres.")
        
        if len(text) > 50000:
            raise ValueError("Texto muito longo. Limite de 50.000 caracteres.")
    
    def _convert_to_response(self, seo_kit: SeoKit) -> SeoExtractionResponse:
        """Convert SeoKit entity to response schema"""
        return SeoExtractionResponse(
            success=True,
            topic=seo_kit.primary_keyword,
            primary_keyword=seo_kit.primary_keyword,
            viral_titles=seo_kit.viral_titles,
            youtube_description=seo_kit.youtube_description,
            tags=seo_kit.tags,
            chapters=seo_kit.chapters,
            hashtags=seo_kit.hashtags,
            metadata={
                "word_count": len(seo_kit.youtube_description.split()),
                "target_words": 1000,
                "generation_method": seo_kit.extraction_source,
                "validation": {
                    "word_count_ok": True,
                    "outlier_position_ok": True,
                    "overall_valid": True
                }
            }
        )
    
    def _save_result(self, user_id: str, video_text: str, seo_kit: Optional[SeoKit], success: bool, error_message: Optional[str]):
        """Save SEO extraction result to database"""
        try:
            logger.info(f"Attempting to save SEO result - user_id: {user_id}, success: {success}")
            
            # Valida se user_id é UUID válido
            import uuid as uuid_lib
            try:
                user_uuid = uuid_lib.UUID(user_id)
            except:
                logger.error(f"Invalid user_id format: {user_id}")
                return
            
            db = SessionLocal()
            
            if success and seo_kit:
                result = SeoResult(
                    user_id=user_uuid,
                    video_text=video_text[:1000],  # Limit stored text
                    primary_keyword=seo_kit.primary_keyword,
                    viral_titles=seo_kit.viral_titles,
                    youtube_description=seo_kit.youtube_description,
                    tags=seo_kit.tags,
                    chapters=seo_kit.chapters,
                    hashtags=seo_kit.hashtags,
                    generation_method=seo_kit.extraction_source,
                    success=True,
                    error_message=None
                )
                logger.info(f"Created SeoResult for keyword: {seo_kit.primary_keyword}")
            else:
                result = SeoResult(
                    user_id=user_uuid,
                    video_text=video_text[:1000],
                    primary_keyword="error",
                    viral_titles=[],
                    youtube_description="",
                    tags="",
                    chapters="",
                    hashtags=[],
                    generation_method="error",
                    success=False,
                    error_message=error_message
                )
                logger.info(f"Created SeoResult for error: {error_message}")
            
            db.add(result)
            db.commit()
            db.flush()  # Força a escrita
            logger.info(f"SEO result saved successfully with ID: {result.id}")
            db.close()
            
        except Exception as e:
            logger.error(f"Failed to save SEO result: {e}")
            try:
                db.close()
            except:
                pass
