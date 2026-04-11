"""SEO Extraction Prompts Repository - Centralized prompt management"""

from typing import Optional

from app.services.seo_chapters_normalize import format_seconds_for_youtube_chapter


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

Chapters rules (CRITICAL):
- "chapters" is one string with lines: TIMESTAMP then space then short title (e.g. 0:00 Hook).
- First line MUST start at 0:00.
- Every timestamp must be BEFORE the video ends.{duration_rules}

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
    def get_seo_extraction_prompt(cls, text: str, video_duration_seconds: Optional[float] = None) -> str:
        """Monta o prompt; se a duração for conhecida, o modelo não deve inventar capítulos além do fim."""
        limited_text = text[:8000] if len(text) > 8000 else text
        duration_rules = ""
        if video_duration_seconds is not None and video_duration_seconds > 0:
            dur_s = float(video_duration_seconds)
            human = format_seconds_for_youtube_chapter(dur_s)
            duration_rules = f"""
- APPROXIMATE VIDEO LENGTH: {dur_s:.0f} seconds total (about {human}). Do NOT place any chapter timestamp at or after the end; the last chapter should start well before {human}.
- Use a sensible number of chapters (about 3–8): short videos (~under 4 min) need fewer markers; align titles to beats/topics actually present in the INPUT_TEXT."""
        else:
            duration_rules = """
- Infer a realistic total length from how much content is in INPUT_TEXT (spoken word pace ~150–160 wpm). Do NOT stretch chapter times beyond that implied length."""
        return cls.SEO_EXTRACTION_PROMPT.format(text=limited_text, duration_rules=duration_rules)
    
    @classmethod
    def get_wealth_building_template(cls) -> str:
        """Get Wealth-Building description template"""
        return cls.WEALTH_BUILDING_TEMPLATE
