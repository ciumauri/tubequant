"""LLM AI Service Implementation - Bridge to existing LLM Gateway"""

from typing import Dict, Any, Optional
import json

from app.core.database import SessionLocal
from app.models.llm_config import UserLLMConfig
from app.services.llm_gateway import LLMGateway

class LLMService:
    """Implementation of AIService using existing LLM Gateway"""
    
    def __init__(self, user_id: Optional[str] = None):
        self.user_id = user_id
        if not self.user_id:
            raise Exception("User ID is required for LLM operations")
        self._db = SessionLocal()
        self.llm_gateway = LLMGateway(db=self._db, user_id=self.user_id)
    
    async def generate_text(self, prompt: str, temperature: float = 0.3,
                          max_tokens: Optional[int] = None) -> str:
        """Generate text using LLM Gateway"""
        try:
            result = self.llm_gateway.ask(
                prompt=prompt,
                temperature=temperature,
                request_type="light_completion",
            )
            return result.strip()
        except Exception as e:
            raise Exception(f"LLM generation failed: {e}")
    
    async def generate_json(self, prompt: str, temperature: float = 0.3,
                          max_tokens: Optional[int] = None) -> Dict[str, Any]:
        """Generate structured JSON response"""
        try:
            # Add JSON instruction to prompt
            json_prompt = f"{prompt}\n\nIMPORTANT: Respond with valid JSON only, no markdown formatting."
            
            result = self.llm_gateway.ask(
                prompt=json_prompt,
                temperature=temperature,
                request_type="seo_extraction",
            )
            
            # Clean and parse JSON
            cleaned_result = result.strip()
            if cleaned_result.startswith("```json"):
                cleaned_result = cleaned_result[7:]
            if cleaned_result.endswith("```"):
                cleaned_result = cleaned_result[:-3]
            
            return json.loads(cleaned_result)
            
        except json.JSONDecodeError as e:
            raise Exception(f"Failed to parse JSON response: {e}")
        except Exception as e:
            raise Exception(f"LLM JSON generation failed: {e}")
    
    def __del__(self):
        """Cleanup database connection"""
        if hasattr(self, '_db'):
            self._db.close()
