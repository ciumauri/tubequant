"""SEO Extraction Prompts Repository - Centralized prompt management"""

class SeoPrompts:
    """Repository for SEO extraction prompts"""
    
    WEALTH_BUILDING_TEMPLATE = """
In this video, you'll learn:
• [First key learning point]
• [Second key learning point] 
• [Third key learning point]
• [Fourth key learning point]

[Main content with detailed explanations]

Comment below what you found most helpful and subscribe for more content like this!
"""

    SEO_EXTRACTION_PROMPT = """
Analyze the input text and extract viral YouTube SEO elements.
Return valid JSON in the SAME LANGUAGE as the input text.

Language rules:
- If the input is English, ALL generated content inside JSON values must be English.
- If the input is Portuguese, ALL generated content inside JSON values must be Portuguese.

JSON rules:
- Keep the JSON KEYS exactly as specified (do NOT translate keys).
- Return ONLY the JSON (no markdown, no explanations).

{{
  "primary_keyword": "term main",
  "viral_titles": ["title 1", "title 2", "title 3"],
  "youtube_description": "description with bullets",
  "tags": "tag1,tag2,tag3",
  "chapters": "0:00 Title\\n1:00 Title",
  "hashtags": ["#tag1", "#tag2"]
}}

INPUT_TEXT: {text}
"""

    @classmethod
    def get_seo_extraction_prompt(cls, text: str) -> str:
        """Get SEO extraction prompt with text"""
        # Limit text to avoid token overflow - reduzido drasticamente
        limited_text = text[:2000] if len(text) > 2000 else text
        return cls.SEO_EXTRACTION_PROMPT.format(text=limited_text)
    
    @classmethod
    def get_wealth_building_template(cls) -> str:
        """Get Wealth-Building description template"""
        return cls.WEALTH_BUILDING_TEMPLATE
