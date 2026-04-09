"""Generic AI Service Interface"""

from abc import ABC, abstractmethod
from typing import Dict, Any, Optional

class AIService(ABC):
    """Abstract interface for AI services"""
    
    @abstractmethod
    async def generate_text(self, prompt: str, temperature: float = 0.3, 
                          max_tokens: Optional[int] = None) -> str:
        """Generate text using AI service"""
        pass
    
    @abstractmethod
    async def generate_json(self, prompt: str, temperature: float = 0.3,
                          max_tokens: Optional[int] = None) -> Dict[str, Any]:
        """Generate structured JSON response"""
        pass
