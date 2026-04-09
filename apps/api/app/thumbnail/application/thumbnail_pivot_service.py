"""
Regeneração Estratégica (Smart Pivot): Groq analisa thumb + feedback e sugere novo prompt.

Fluxo: imagem atual + feedback → Groq (Diretor de Arte) → novo image prompt
→ Cloudflare gera NOVA imagem (mesmo worker que Gerar Viral, ~1 min) → ThumbnailQualityGuardService.
"""
import base64
import io
import logging
import re
import time
from typing import Any

from app.services.image_service import build_thumbnail_prompt_free
from app.services.cloudflare_image_service import (
    CloudflareWorkerError,
    generate_image_cloudflare_worker,
)
from app.thumbnail.infra.groq_vision_adapter import GroqVisionAdapter
from app.thumbnail.application.thumbnail_quality_guard_service import ThumbnailQualityGuardService

logger = logging.getLogger(__name__)

PIVOT_SYSTEM = """You are a Creative Director for YouTube thumbnails. The user generated this thumbnail but gave feedback to improve it.

Your task: Suggest a NEW image prompt in English for a thumbnail generator (single scene, no text in image). The prompt must:
1) Address the user's feedback directly.
2) Keep high CTR potential (clear focal point, dramatic lighting, strong composition).
3) Be specific about lighting, mood, and framing (e.g. "dark dramatic lighting", "close-up", "exploding").

Output ONLY the new image prompt, nothing else. No quotes, no explanation, no preamble."""


def _build_pivot_prompt(feedback: str, archetype: str, niche: str) -> str:
    niche_ctx = f" Niche: {niche}." if (niche or "").strip() else ""
    arch_ctx = f" Archetype: {archetype}." if (archetype or "").strip() else ""
    return (
        f"{PIVOT_SYSTEM}\n\n"
        f"User feedback: {feedback}\n"
        f"{arch_ctx}{niche_ctx}\n\n"
        "Output only the new image prompt:"
    ).strip()


def _resize_data_url_for_vision(data_url: str, max_size: int = 768) -> str:
    """Reduz a imagem para evitar limite de payload da API Groq (mantém aspect ratio)."""
    if not data_url or not data_url.startswith("data:") or "," not in data_url:
        return data_url
    try:
        header, b64 = data_url.split(",", 1)
        raw_bytes = base64.standard_b64decode(b64)
        from PIL import Image
        img = Image.open(io.BytesIO(raw_bytes)).convert("RGB")
        w, h = img.size
        if w <= max_size and h <= max_size:
            return data_url
        if w >= h:
            new_w, new_h = max_size, max(1, int(h * max_size / w))
        else:
            new_w, new_h = max(1, int(w * max_size / h)), max_size
        img = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=85)
        out_b64 = base64.standard_b64encode(buf.getvalue()).decode("ascii")
        return f"data:image/jpeg;base64,{out_b64}"
    except Exception as e:
        logger.warning("Resize for vision failed, using original: %s", e)
        return data_url


def _clean_suggested_prompt(raw: str) -> str:
    """Remove quotes and extra whitespace from Groq output."""
    if not raw or not raw.strip():
        return "Dramatic cinematic thumbnail scene, high contrast, viral style."
    s = raw.strip()
    for pattern in (r'^["\']+(.*)["\']+$', r'^Prompt:\s*(.+)$', r'^Image prompt:\s*(.+)$'):
        m = re.match(pattern, s, re.IGNORECASE | re.DOTALL)
        if m:
            s = m.group(1).strip()
    return s[:2000] if len(s) > 2000 else s


class ThumbnailPivotService:
    """
    Regeneração Estratégica: analisa thumb atual + feedback do usuário,
    gera novo prompt via Groq, gera nova imagem no Cloudflare e aplica Quality Guard.
    """

    def __init__(self, groq_api_key: str):
        if not (groq_api_key or "").strip():
            raise ValueError("Groq API key é obrigatória para o Pivot (BYOK)")
        self._groq = GroqVisionAdapter(groq_api_key.strip())
        self._quality_guard = ThumbnailQualityGuardService(groq_api_key.strip())

    def run(
        self,
        image_data_url: str,
        feedback: str,
        overlay_text: str,
        *,
        niche: str | None = None,
        archetype: str = "",
        aspect_ratio: str = "16:9",
        model: str | None = None,
    ) -> dict[str, Any]:
        """
        Executa o pivot: Groq sugere novo prompt → Cloudflare gera → Quality Guard.

        Args:
            image_data_url: data URL da thumbnail atual (para a Groq analisar).
            feedback: texto do usuário (ex: "mais sombrio", "menos texto").
            overlay_text: texto para overlay na nova thumb.
            niche, archetype: contexto para o prompt de pivot.
            aspect_ratio, model: parâmetros do Cloudflare.

        Returns:
            dict com image_url (data URL ou path), download_url, prompt_used,
            thumbnail_audit, thumbnail_concept_used (novo conceito).
        """
        t0 = time.monotonic()
        pivot_prompt = _build_pivot_prompt(feedback, archetype, niche or "")
        suggested = self._groq.suggest_text(image_data_url, pivot_prompt)
        t1 = time.monotonic()
        logger.info("pivot: Groq suggest_text done in %.1fs", t1 - t0)

        new_concept = _clean_suggested_prompt(suggested)
        if not new_concept:
            new_concept = "Dramatic cinematic thumbnail scene, high contrast, viral style."

        full_prompt = build_thumbnail_prompt_free(new_concept, None)
        logger.info("pivot: calling Cloudflare worker (same as Gerar Viral, expect ~30-90s)...")
        try:
            data_url = generate_image_cloudflare_worker(
                full_prompt,
                model=model,
                aspect_ratio=aspect_ratio or "16:9",
            )
        except CloudflareWorkerError as e:
            raise RuntimeError(e.detail) from e
        except Exception as e:
            logger.exception("Cloudflare generate_image failed: %s", e)
            raise RuntimeError(f"Cloudflare Worker: {e}") from e
        t2 = time.monotonic()
        logger.info("pivot: Cloudflare worker returned in %.1fs", t2 - t1)
        if not data_url:
            raise RuntimeError(
                "Falha ao gerar imagem no Cloudflare Worker (resposta vazia ou muito pequena). "
                "O Refinar Estratégia gera uma NOVA imagem e deve levar tempo similar ao Gerar Viral."
            )

        overlay = (overlay_text or "").strip() or "WATCH NOW"
        try:
            image_url, thumbnail_audit = self._quality_guard.run(
                data_url,
                overlay,
                niche=niche,
                archetype=archetype,
                emotion="",
            )
        except Exception as e:
            logger.exception("Quality Guard run failed: %s", e)
            raise

        prompt_used = f"{full_prompt}\n\nTypography overlay (Python): \"{overlay}\""
        return {
            "image_url": image_url,
            "raw_data_url": data_url,
            "prompt_used": prompt_used,
            "thumbnail_text": overlay,
            "thumbnail_concept_used": new_concept,
            "thumbnail_audit": thumbnail_audit,
            "model_used": "TubeQuant AI",
            "tier_at_generation": "cloudflare",
        }
