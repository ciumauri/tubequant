"""
Thumbnail Auto-Score: auditoria agressiva da thumbnail gerada via Groq Vision.
Valida legibilidade, contraste e se a imagem evoca a emoção do arquétipo.
"""
import logging
from typing import Any

from app.thumbnail.infra.groq_vision_adapter import GroqVisionAdapter

logger = logging.getLogger(__name__)

# Prompt de auditoria agressiva: pente fino em legibilidade e contraste (gold standard: thumb cinematográfica com texto em canto)
THUMBNAIL_AUDIT_SYSTEM = """You are an expert in YouTube thumbnail CTR and graphic design. Analyze the thumbnail and give a strict verdict.
Role: Expert in CTR and visual design.
Task: Reject anything that would hurt click-through rate, especially on mobile (small size, low brightness).

What to check:
1) Central visual: Identify the main subject (e.g. human figure, object, portal). One clear focal point is good.
2) Text position: Often lower third / bottom band (YouTube style). Note where the overlay text is relative to the subject.
3) Contrast per zone: If text has multiple lines or colors, check EACH part. Red text on dark/reddish background = poor contrast. Yellow on dark = usually OK. White with thick black stroke = good. Score down if any part of the text would "disappear" on mobile.
4) Stroke (outline): Thin stroke on text = low score. Suggest "thicker black stroke" in fix_suggestion when text blends.
5) Color unity: If one line is yellow and another red, and the red line sits over a similar-colored area, suggest "use white or yellow for both lines" or "thicker black stroke on the red part".

Rejection criteria (Score < 50):
- Text unreadable or any line blends with background.
- Visual clutter: too many elements, no clear focus.
- Broken promise: image has nothing to do with the intended archetype/emotion.

Respond ONLY with a JSON object (no markdown) with these exact keys:
- "technical_score": number 0-100 (overall quality for CTR; 80+ = approved)
- "readability": "Good" or "Bad"
- "contrast_issue": true or false (true if any part of the text is hard to read against background)
- "strong_points": 1-3 sentences on what works (legibility, contrast, visual impact). Always fill this.
- "critique": short explanation of what is wrong (or "OK" if score >= 80)
- "fix_suggestion": concrete fix, e.g. "thicker black stroke on the lower line", "change lower line to white or yellow for contrast", "use white text with black stroke for unity". Use "—" if nothing to fix."""


def build_audit_prompt(
    niche: str | None,
    archetype: str,
    expected_overlay: str,
    emotion: str,
) -> str:
    """Monta o prompt de auditoria incluindo arquétipo e emoção para validação."""
    niche_ctx = f" for the niche '{niche}'" if niche else ""
    return (
        f"{THUMBNAIL_AUDIT_SYSTEM}\n\n"
        f"Context{niche_ctx}:\n"
        f"- Archetype: {archetype}\n"
        f"- Expected overlay text: {expected_overlay}\n"
        f"- Intended emotion: {emotion}\n\n"
        "Evaluate: 1) Is the text readable and well contrasted? 2) Does the image evoke the emotion above? 3) Technical score 0-100 for CTR potential. Output the JSON now."
    )


def parse_audit_response(raw: dict[str, Any]) -> dict[str, Any]:
    """Normaliza o retorno da Groq para o formato esperado."""
    score = raw.get("technical_score")
    if score is not None and not isinstance(score, (int, float)):
        try:
            score = int(score) if isinstance(score, str) else 70
        except (ValueError, TypeError):
            score = 70
    if score is None:
        score = 70
    score = max(0, min(100, int(score)))

    readability = raw.get("readability", "Good")
    if isinstance(readability, str):
        readability = "Good" if readability.lower() in ("good", "ok", "yes") else "Bad"

    contrast = raw.get("contrast_issue")
    if not isinstance(contrast, bool):
        contrast = str(contrast).lower() in ("true", "1", "yes", "y")

    strong_pts = str(raw.get("strong_points", "")).strip() or ""
    if not strong_pts and score >= 70:
        strong_pts = "Thumbnail has good readability and visual impact for CTR."

    return {
        "technical_score": score,
        "readability": readability,
        "contrast_issue": contrast,
        "strong_points": strong_pts,
        "critique": str(raw.get("critique", "")).strip() or "—",
        "fix_suggestion": str(raw.get("fix_suggestion", "")).strip() or "—",
    }


class ThumbnailAuditorService:
    """Audita thumbnail gerada via Groq Vision (BYOK: api_key do usuário)."""

    def __init__(self, groq_api_key: str):
        self._adapter = GroqVisionAdapter(groq_api_key)

    def audit(
        self,
        image_data_url: str,
        *,
        niche: str | None = None,
        archetype: str = "",
        expected_overlay: str = "",
        emotion: str = "",
    ) -> dict[str, Any]:
        """
        Envia a thumbnail (data URL) para a Groq e retorna o veredito.
        Retorna dict com technical_score, readability, contrast_issue, strong_points, critique, fix_suggestion.
        """
        prompt = build_audit_prompt(niche, archetype, expected_overlay, emotion)
        raw = self._adapter.analyze_image(image_data_url, prompt)
        result = parse_audit_response(raw)
        logger.info(
            "Thumbnail audit: score=%s readability=%s contrast_issue=%s",
            result["technical_score"],
            result["readability"],
            result["contrast_issue"],
        )
        return result
