"""
Thumbnail Quality Guard: orquestra overlay + auditoria Groq Vision + auto-fix.

Qualidade Premium Total em todos os lançamentos: este fluxo roda para todos os usuários;
o único limite é a quantidade de lançamentos por mês (aplicado em rate limit/quota).
Quando o usuário tem Groq BYOK: auditoria + auto-fix (score < 80 → presets de cor/borda).
Sem Groq: overlay default aplicado, sem auditoria.
"""
import logging
from typing import Any

from app.services.image_service import (
    apply_text_overlay_safe_zone,
    ImageGenerationError,
)
from app.thumbnail.application.thumbnail_auditor_service import ThumbnailAuditorService

logger = logging.getLogger(__name__)

# Nota mínima para aprovar thumbnail sem auto-fix (Qualidade Premium)
APPROVED_SCORE = 80

# Presets de overlay para auto-fix quando a auditoria reprova (ordem de tentativa)
AUTO_FIX_PRESETS = ("colorful", "dark_bg", "light_bg")


class ThumbnailQualityGuardService:
    """
    Orquestra geração de overlay, auditoria Groq Vision e auto-fix.

    Uso: após ter a imagem bruta (sem texto) e o texto de overlay, chame run()
    com a chave Groq (BYOK). Se a nota for < 80, o serviço tenta presets
    alternativos de cor/borda e devolve o melhor resultado.
    """

    def __init__(self, groq_api_key: str | None):
        self._groq_api_key = (groq_api_key or "").strip() or None
        self._auditor = ThumbnailAuditorService(self._groq_api_key) if self._groq_api_key else None

    def run(
        self,
        raw_image_data_url: str,
        overlay_text: str,
        *,
        niche: str | None = None,
        archetype: str = "",
        emotion: str = "",
    ) -> tuple[str, dict[str, Any] | None]:
        """
        Aplica overlay, audita com Groq e, se score < 80, tenta auto-fix.

        Args:
            raw_image_data_url: data URL da imagem bruta (sem overlay).
            overlay_text: texto para estampar na thumb.
            niche: nicho (opcional) para contexto da auditoria.
            archetype: arquétipo da thumb (opcional).
            emotion: emoção esperada (opcional).

        Returns:
            (data_url_final, audit_dict ou None).
            Se não houver Groq, audit_dict é None e retorna apenas overlay default.
        """
        if not overlay_text or not overlay_text.strip():
            return raw_image_data_url, None

        try:
            image_with_overlay = apply_text_overlay_safe_zone(
                raw_image_data_url,
                overlay_text,
                position_mode="bottom_center",
            )
        except ImageGenerationError:
            logger.warning("QualityGuard: falha ao aplicar overlay default, retornando imagem bruta")
            return raw_image_data_url, None

        if not self._auditor:
            return image_with_overlay, None

        audit = self._auditor.audit(
            image_with_overlay,
            niche=niche,
            archetype=archetype,
            expected_overlay=overlay_text,
            emotion=emotion,
        )
        if audit["technical_score"] >= APPROVED_SCORE:
            logger.info("QualityGuard: aprovado com score %s", audit["technical_score"])
            return image_with_overlay, audit

        best_url = image_with_overlay
        best_audit = audit
        for preset in AUTO_FIX_PRESETS:
            try:
                retry_url = apply_text_overlay_safe_zone(
                    raw_image_data_url,
                    overlay_text,
                    position_mode="bottom_center",
                    overlay_preset=preset,
                )
                retry_audit = self._auditor.audit(
                    retry_url,
                    niche=niche,
                    archetype=archetype,
                    expected_overlay=overlay_text,
                    emotion=emotion,
                )
                if retry_audit["technical_score"] > best_audit["technical_score"]:
                    best_url = retry_url
                    best_audit = retry_audit
                    logger.info("QualityGuard: auto-fix preset=%s score=%s", preset, retry_audit["technical_score"])
                if best_audit["technical_score"] >= APPROVED_SCORE:
                    break
            except Exception as e:
                logger.debug("QualityGuard: preset %s falhou: %s", preset, e)
                continue

        return best_url, best_audit
