from dataclasses import dataclass
from typing import List

@dataclass
class SeoKit:
    """Entity representing a complete SEO kit for YouTube content"""
    primary_keyword: str
    viral_titles: List[str]
    youtube_description: str
    tags: str
    chapters: str
    hashtags: List[str]
    # ai = LLM normal; script_fallback = determinístico (falha LLM / JSON inválido)
    extraction_source: str = "ai"
    
    def __post_init__(self):
        """Validate SEO kit data"""
        if not self.primary_keyword:
            raise ValueError("Primary keyword is required")
        if len(self.viral_titles) != 3:
            raise ValueError("Exactly 3 viral titles are required")
        if not self.youtube_description:
            raise ValueError("YouTube description is required")
        if not self.tags:
            raise ValueError("Tags are required")
        if not self.chapters:
            raise ValueError("Chapters are required")
        if not self.hashtags:
            raise ValueError("Hashtags are required")
