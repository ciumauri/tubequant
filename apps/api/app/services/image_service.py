"""
Serviço de geração de imagem BYOK: usa a chave Gemini do usuário (config de LLM)
e chama a API oficial do Google (Nano Banana / Gemini Image ou Imagen 4).
Ref: https://ai.google.dev/gemini-api/docs/image-generation
     https://ai.google.dev/gemini-api/docs/imagen
"""
import base64
import io
import logging
import re
from typing import TYPE_CHECKING, Literal, Optional

if TYPE_CHECKING:
    from PIL import Image

logger = logging.getLogger(__name__)

# Zona morta do YouTube (duração do vídeo): últimos 20% largura, últimos 15% altura
DEAD_ZONE_WIDTH_RATIO = 0.20
DEAD_ZONE_HEIGHT_RATIO = 0.15

TextOverlayPosition = Literal["top_left", "top_right", "bottom_left", "bottom_center"]

# Presets de overlay para Auto-Fix (Thumbnail Auto-Score): contraste por tipo de fundo
OverlayPreset = Literal["default", "dark_bg", "light_bg", "colorful"]

DEFAULT_SIZE = "16:9"

# Motor Standard (default): Imagen 4 Generate — 25 RPD no plano Basic
# Ref: https://ai.google.dev/gemini-api/docs/imagen
MODEL_IMAGEN_4_GENERATE = "imagen-4.0-generate-001"   # Imagen 4 Generate (25 RPD)

# Motor Pro (Premium): Nano Banana 2 — composição e transferência de estilo (requer key + tier)
MODEL_NANO_BANANA_2 = "gemini-3.1-flash-image-preview"   # Gemini 3.1 Flash Image
MODEL_NANO_BANANA_PRO = "gemini-3-pro-image-preview"     # Nano Banana Pro (Gemini 3 Pro Image)

# Compatibilidade com nomes antigos
MODEL_IMAGE_FREE = MODEL_NANO_BANANA_2
MODEL_IMAGE_PRO = MODEL_NANO_BANANA_PRO
MODEL_IMAGEN_4_FAST = "imagen-4.0-fast-generate-001"


def _get_parts(response: object) -> list:
    """Extrai parts da resposta (SDK pode expor .parts ou .candidates[0].content.parts)."""
    if hasattr(response, "parts") and response.parts is not None:
        return list(response.parts)
    if hasattr(response, "candidates") and response.candidates:
        c = response.candidates[0]
        if hasattr(c, "content") and c.content and hasattr(c.content, "parts"):
            return list(c.content.parts)
    return []


def _extract_api_error_message(exc: Exception) -> Optional[str]:
    """
    Extrai a mensagem real da API do Gemini a partir da exceção (ex.: ClientError 429 com body).
    Retorna None se não houver mensagem extraível.
    """
    # ClientError(status_code, response) — response pode ser dict ou objeto com error.message
    if hasattr(exc, "args") and len(exc.args) >= 2:
        body = exc.args[1]
        err = body.get("error") if isinstance(body, dict) else getattr(body, "error", None)
        if err is not None:
            err = err if isinstance(err, dict) else (getattr(err, "__dict__", None) or {})
            message = err.get("message") if isinstance(err, dict) else getattr(err, "message", None)
            if isinstance(message, str) and message.strip():
                msg_lower = message.lower()
                # Imagen apenas em planos pagos (ex.: "Imagen 3 is only available on paid plans")
                if "only available on paid plans" in msg_lower or ("paid plans" in msg_lower and "imagen" in msg_lower):
                    return (
                        "O Imagen exige plano pago na sua conta Google. "
                        "Use o modelo Pro (Nano Banana 2) aqui no app — ele usa sua mesma chave e pode ter cota na sua conta. "
                        "Ou ative o faturamento em https://ai.dev/projects para usar o Imagen."
                    )
                # Extrair tempo de retry (ex.: "Please retry in 26.32s")
                retry_sec = None
                details = (body.get("details") if isinstance(body, dict) else getattr(body, "details", None)) or []
                for detail in details:
                    if isinstance(detail, dict):
                        delay = detail.get("retryDelay") or detail.get("retry_delay")
                        if delay is not None:
                            if isinstance(delay, str) and delay.endswith("s"):
                                try:
                                    retry_sec = int(float(delay[:-1]))
                                except (ValueError, TypeError):
                                    pass
                            break
                # "limit: 0" = modelo sem cota gratuita na conta; senão = cota estourada
                if "limit: 0" in message or "limit: 0," in message:
                    base = (
                        "Este modelo de imagem não tem cota gratuita na sua conta (limite 0). "
                        "Ative o faturamento no projeto em https://ai.google.dev/gemini-api/docs/rate-limits ou use uma chave de projeto com free tier para geração de imagens."
                    )
                else:
                    base = (
                        "Limite de cota da API Gemini atingido. "
                        "Verifique uso em https://ai.dev/rate-limit. "
                        "Aguarde o reset (por minuto/dia) ou use uma conta com plano pago."
                    )
                if retry_sec is not None:
                    return f"{base}\nTente novamente em aproximadamente {retry_sec} segundos."
                return base
    # Fallback: str(e) pode conter "429 ... {'error': {'message': '...'}}"
    raw = str(exc)
    if "only available on paid plans" in raw.lower() or ("paid plans" in raw.lower() and "imagen" in raw.lower()):
        return (
            "O Imagen exige plano pago na sua conta Google. "
            "Use o modelo Pro (Nano Banana 2) aqui no app — ele usa sua mesma chave e pode ter cota na sua conta. "
            "Ou ative o faturamento em https://ai.dev/projects para usar o Imagen."
        )
    match = re.search(r"'message':\s*'([^']*(?:\\.[^']*)*)'", raw)
    if match:
        return match.group(1).replace("\\n", "\n").strip()
    return None


def _response_error_message(response: object) -> Optional[str]:
    """
    Se a API retornou 200 mas com erro no body (ex.: quota 429), extrai mensagem.
    Retorna None se não houver indicador de erro.
    """
    msg_lower = ""
    # prompt_feedback (bloqueio no prompt)
    if hasattr(response, "prompt_feedback") and response.prompt_feedback is not None:
        pf = response.prompt_feedback
        if hasattr(pf, "block_reason") and pf.block_reason:
            msg_lower = str(pf.block_reason).lower()
        if hasattr(pf, "block_reason_message") and getattr(pf, "block_reason_message", None):
            msg_lower = (msg_lower + " " + str(pf.block_reason_message)).lower()
    # candidates[0].finish_reason
    if hasattr(response, "candidates") and response.candidates:
        c = response.candidates[0]
        if hasattr(c, "finish_reason") and c.finish_reason:
            msg_lower = (msg_lower + " " + str(c.finish_reason)).lower()
        if hasattr(c, "safety_ratings"):
            msg_lower = msg_lower + " safety"
    # Atributos comuns de erro em respostas (alguns SDKs expõem error/code)
    for attr in ("error", "message", "status", "code"):
        if hasattr(response, attr):
            val = getattr(response, attr, None)
            if val is not None:
                msg_lower = (msg_lower + " " + str(val)).lower()
    # Erro aninhado (ex.: response.error.message ou response.error.code)
    err = getattr(response, "error", None)
    if err is not None:
        for attr in ("message", "code", "status", "reason"):
            if hasattr(err, attr):
                v = getattr(err, attr, None)
                if v is not None:
                    msg_lower = (msg_lower + " " + str(v)).lower()
    if "429" in msg_lower or "quota" in msg_lower or "resource_exhausted" in msg_lower or "rate_limit" in msg_lower or "rate limit" in msg_lower:
        return "Limite de uso da API Gemini atingido. Tente mais tarde ou use outra chave."
    if "block" in msg_lower or "safety" in msg_lower:
        return "Resposta bloqueada pela API (conteúdo ou segurança). Tente outro prompt."
    return None


def _extract_image_data(part: object) -> Optional[bytes]:
    """Extrai bytes da imagem de um part (inline_data.data ou as_image())."""
    if getattr(part, "inline_data", None) is not None:
        idata = part.inline_data
        if getattr(idata, "data", None) is not None:
            return idata.data
    if hasattr(part, "as_image") and callable(part.as_image):
        img = part.as_image()
        if img is not None and hasattr(img, "save"):
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            return buf.getvalue()
    return None


def _is_no_quota_error(message: str) -> bool:
    """True se a mensagem indica que o modelo não tem cota (limite 0) na conta."""
    if not message:
        return False
    m = message.lower()
    return "limit: 0" in m or "limite 0" in m or "não tem cota gratuita" in m


def _is_nano_banana_model(model: str) -> bool:
    """True se o modelo é Nano Banana (Gemini Image), não Imagen."""
    return model in (MODEL_NANO_BANANA_2, MODEL_NANO_BANANA_PRO) or (
        "gemini" in (model or "").lower() and "image" in (model or "").lower()
    )


def _generate_via_imagen(
    prompt: str,
    *,
    api_key: str,
    aspect_ratio: str = "16:9",
    model: str = MODEL_IMAGEN_4_GENERATE,
) -> str:
    """
    Gera imagem via Imagen 4 (generate_images). Motor Standard — 25 RPD no plano Basic.
    Retorna data URL. Levanta ImageGenerationError em falha.
    """
    from google.generativeai import genai
    from google.generativeai import types

    client = genai.Client(api_key=api_key)
    if not hasattr(client.models, "generate_images"):
        raise ImageGenerationError(
            "Imagen 4 requer SDK com generate_images. Atualize: pip install -U google-genai"
        )
    ar = aspect_ratio if aspect_ratio in ("1:1", "3:4", "4:3", "9:16", "16:9") else "16:9"
    config = types.GenerateImagesConfig(
        number_of_images=1,
        aspect_ratio=ar,
    )
    try:
        response = client.models.generate_images(
            model=model,
            prompt=prompt[:8000],
            config=config,
        )
    except Exception as e:
        logger.exception("Imagen 4 generation failed: %s", e)
        api_msg = _extract_api_error_message(e)
        if api_msg and ("quota" in api_msg.lower() or "limit" in api_msg.lower() or "25" in api_msg):
            raise ImageGenerationError(
                "Limite do Imagen 4 (25/dia) atingido. Use o modelo Pro (Nano Banana 2) para mais gerações."
            )
        raise ImageGenerationError(api_msg or str(e) or "Imagen 4 falhou. Tente o modelo Pro (Nano Banana 2).")

    if not getattr(response, "generated_images", None) or not response.generated_images:
        raise ImageGenerationError("Imagen 4 não retornou imagem. Tente outro prompt.")

    gen_image = response.generated_images[0]
    data: Optional[bytes] = None
    if hasattr(gen_image, "image_bytes") and gen_image.image_bytes:
        data = base64.standard_b64decode(gen_image.image_bytes)
    img_obj = getattr(gen_image, "image", None)
    if data is None and img_obj is not None and hasattr(img_obj, "save"):
        buf = io.BytesIO()
        img_obj.save(buf, format="PNG")
        data = buf.getvalue()
    if not data:
        raise ImageGenerationError("Imagen 4 retornou resposta sem dados de imagem.")

    b64 = base64.standard_b64encode(data).decode("ascii")
    return f"data:image/png;base64,{b64}"


class ImageGenerationError(Exception):
    """Erro na geração de imagem; mensagem deve ser exibida ao usuário."""

    def __init__(self, message: str):
        self.message = message
        super().__init__(message)


def generate_image_via_gemini(
    prompt: str,
    *,
    api_key: str,
    model: str = MODEL_NANO_BANANA_2,
    aspect_ratio: str = "16:9",
) -> str:
    """
    Gera imagem via Gemini (Nano Banana 2 / Pro). Motor Pro — requer API key e tier.
    Retorna data URL. Em falha, levanta ImageGenerationError.
    """
    key = (api_key or "").strip()
    if not key:
        raise ImageGenerationError(
            "Configure o Gemini nas configurações de LLM (sua API key) para gerar thumbnails."
        )

    try:
        from google.generativeai import genai

        client = genai.Client(api_key=key)
        # Chamada mínima como na doc: model + contents, sem config (evita ImageConfig/GenerateContentConfig)
        response = client.models.generate_content(
            model=model,
            contents=[prompt[:8000]],
        )

        # API pode retornar 200 com erro no body (ex.: 429 quota) — inspecionar antes de assumir sucesso
        err_msg = _response_error_message(response)
        if err_msg:
            raise ImageGenerationError(err_msg)

        parts = _get_parts(response)
        for part in parts:
            data = _extract_image_data(part)
            if data:
                b64 = base64.standard_b64encode(data).decode("ascii")
                return f"data:image/png;base64,{b64}"

        # Sem imagem: pode ser quota/erro já no body (rechecar) ou só “não gerou”
        err_msg = _response_error_message(response)
        raise ImageGenerationError(
            err_msg or "A API do Gemini não retornou imagem. Tente outro prompt ou modelo (ex.: Free)."
        )
    except ImageGenerationError:
        raise
    except Exception as e:
        logger.exception("Gemini image generation failed: %s", e)
        msg = str(e).strip() or "Erro desconhecido na geração de imagem."
        # Extrair mensagem real da API quando disponível (ex.: ClientError com body error.message)
        api_message = _extract_api_error_message(e)
        if api_message:
            msg = api_message
        elif "api_key" in msg.lower() or "invalid" in msg.lower() or "401" in msg or "403" in msg:
            msg = "Chave Gemini inválida ou sem permissão. Verifique nas configurações de LLM."
        elif "429" in msg or "quota" in msg.lower() or "resource_exhausted" in msg.lower() or ("rate" in msg.lower() and "limit" in msg.lower()):
            msg = "Limite de cota do Nano Banana 2 atingido. Verifique em https://ai.dev/rate-limit ou use o modelo Standard (Imagen 4)."
        elif "404" in msg or "not found" in msg.lower():
            msg = "Modelo de imagem não disponível. Verifique a documentação do Gemini."
        raise ImageGenerationError(msg)


def call_nano_banana(
    prompt: str,
    *,
    model: str = MODEL_NANO_BANANA_2,
    image_size: str = DEFAULT_SIZE,
    num: int = 1,
    api_key: Optional[str] = None,
) -> str:
    """
    Gera imagem via Gemini (Nano Banana 2). Motor Pro. Levanta ImageGenerationError em falha.
    """
    return generate_image_via_gemini(
        prompt,
        api_key=api_key or "",
        model=model,
        aspect_ratio=image_size or DEFAULT_SIZE,
    )


def generate_thumbnail_image(
    visual_context: str,
    *,
    api_key: str,
    aspect_ratio: str = "16:9",
    tier: str = "standard",
    text_overlay: Optional[str] = None,
    force_python_overlay: bool = False,
) -> tuple[str, str, str]:
    """
    Gera thumbnail com fallback e sanitização de texto.
    visual_context: descrição do elemento visual central (1 frase EN), extraída do roteiro ou do título.
    1. Sanitiza o texto de overlay (máx. 30 chars, 3-4 palavras).
    2. Se force_python_overlay: gera imagem SEM texto e carimba o texto via PIL (Safe Zone).
    3. Senão: tenta o motor do tier; se standard e falhar (ex.: plano pago Imagen), fallback para Nano Banana 2.
    Retorna (data_url, model_used_label, prompt_used).
    """
    clean_text = _sanitize_overlay_text(text_overlay) if text_overlay else ""
    ctx = (visual_context or "").strip() or "Central visual based on the video topic."

    if force_python_overlay and clean_text:
        prompt_no_text = (
            build_thumbnail_prompt_pro(ctx, None)
            if (tier or "standard").lower() == "pro"
            else build_thumbnail_prompt_free(ctx, None)
        )
        try:
            url = _generate_via_imagen(
                prompt_no_text,
                api_key=api_key,
                aspect_ratio=aspect_ratio,
                model=MODEL_IMAGEN_4_GENERATE,
            )
            label = "Imagen 4"
        except ImageGenerationError:
            prompt_no_text = build_thumbnail_prompt_pro(ctx, None)
            url = generate_image_via_gemini(
                prompt_no_text,
                api_key=api_key,
                model=MODEL_NANO_BANANA_2,
                aspect_ratio=aspect_ratio,
            )
            label = "Nano Banana 2"
        url = apply_text_overlay_safe_zone(url, clean_text, position_mode="bottom_center")
        prompt_used = f"{prompt_no_text}\n\nTypography overlay (Python): \"{clean_text}\""
        return url, label, prompt_used

    use_pro = (tier or "standard").lower() == "pro"
    if use_pro:
        final_prompt = build_thumbnail_prompt_pro(ctx, clean_text or None)
        url = generate_image_via_gemini(
            final_prompt,
            api_key=api_key,
            model=MODEL_NANO_BANANA_2,
            aspect_ratio=aspect_ratio,
        )
        return url, "Nano Banana 2", final_prompt

    final_prompt = build_thumbnail_prompt_free(ctx, clean_text or None)
    try:
        url = _generate_via_imagen(
            final_prompt,
            api_key=api_key,
            aspect_ratio=aspect_ratio,
            model=MODEL_IMAGEN_4_GENERATE,
        )
        return url, "Imagen 4", final_prompt
    except ImageGenerationError:
        try:
            fallback_prompt = build_thumbnail_prompt_pro(ctx, clean_text or None)
            url = generate_image_via_gemini(
                fallback_prompt,
                api_key=api_key,
                model=MODEL_NANO_BANANA_2,
                aspect_ratio=aspect_ratio,
            )
            return url, "Nano Banana 2 (Fallback)", fallback_prompt
        except Exception as e2:
            raise ImageGenerationError(f"Falha total na geração: {e2}") from e2


# Quando NÃO há overlay: a IA não deve desenhar texto (referências só visuais).
_NO_TEXT_IN_IMAGE = (
    "The image must contain ZERO text: no words, no letters, no labels. "
    "Pop culture references must be visual only: colors, shapes, icons; never actual text."
)

# Uma cena clara: máx. 3 elementos visuais (evita "chain + machine + gears + coins + symbols").
MAX_VISUAL_COMPLEXITY_WORDS = 18

# Linguagem explícita de ação aumenta chance do modelo gerar movimento dramático (não objeto estático).
ACTION_WORDS = ("breaking", "exploding", "shattering", "transforming", "bursting", "snapping", "cracking")

# Reescreve frases fracas para ação visual explícita (ex.: "snapping in half" → "breaking into two pieces mid-air").
_ACTION_REWRITES = [
    (r"snapping in half\s*dramatically?", "breaking into two pieces mid-air, dramatic motion, fragments separating"),
    (r"snapping in half", "breaking into two pieces mid-air, fragments separating"),
    (r"cracked in half", "cracked in half with pieces separating, dramatic motion"),
    (r"breaking apart", "breaking apart, dramatic motion, pieces separating"),
]

_ONE_SCENE_RULE = "One simple scene only. Do not add extra elements, machines, or multiple subjects."

_ACTION_SUFFIX = " Extreme close-up, strong focal point on the action. Rim lighting highlighting the motion."


def _reinforce_action_visual(visual: str) -> str:
    """
    Reforça linguagem de ação para o modelo de imagem executar o movimento (não gerar objeto estático).
    Ex.: "a credit card snapping in half" → "a credit card breaking into two pieces mid-air, fragments separating".
    """
    s = (visual or "").strip()
    if not s:
        return s
    v_lower = s.lower()
    for pattern, replacement in _ACTION_REWRITES:
        s = re.sub(pattern, replacement, s, flags=re.IGNORECASE)
        s = s.strip()
    return s


def _has_action_word(visual: str) -> bool:
    v = (visual or "").lower()
    return any(w in v for w in ACTION_WORDS)


def _simplify_central_visual(visual: str, max_words: int = MAX_VISUAL_COMPLEXITY_WORDS) -> str:
    """
    Garante um único conceito visual (ex.: "a chain transforming into streams of money").
    Se vier texto longo ou com muitos elementos, usa só a primeira frase ou primeiros max_words.
    """
    s = (visual or "").strip()
    if not s:
        return "Central visual based on the video topic."
    # Primeira frase (até o primeiro ponto que termina frase)
    first_sentence = s.split(".")[0].strip()
    if first_sentence:
        s = first_sentence
    words = s.split()
    if len(words) <= max_words:
        return s
    return " ".join(words[:max_words]).strip()


def _sanitize_overlay_text(text: Optional[str], max_chars: int = 30, max_words: int = 4) -> str:
    """
    Sanitização do texto de overlay: remove aspas e pontos, limita a max_chars e a max_words.
    Garante texto curto e legível para qualquer IA (Gemini, GPT, Midjourney).
    """
    if not text or not str(text).strip():
        return "WATCH NOW"
    s = str(text).strip()
    s = re.sub(r'["\'.]+', "", s)
    s = re.sub(r"[^\w\s!?]", "", s)
    words = s.upper().split()[:max_words]
    s = " ".join(words) if words else "WATCH NOW"
    return s[:max_chars] if len(s) > max_chars else s or "WATCH NOW"


def _build_prompt_with_typography(visual_context: str, short_thumb_text: str) -> str:
    """Formato estável: UMA cena central + typography. NUNCA inclui metadados Python no prompt."""
    text_clean = _sanitize_overlay_text(short_thumb_text)
    central = _simplify_central_visual(visual_context or "")
    central = _reinforce_action_visual(central)
    action_suffix = _ACTION_SUFFIX if _has_action_word(central) else ""
    return (
        f"Cinematic YouTube thumbnail, high contrast, vibrant colors. "
        f"Central Visual (one simple scene only): {central}. "
        f"{_ONE_SCENE_RULE} "
        "Framing: keep the subject's face and eyes in the upper two-thirds; leave the lower third calmer and less busy "
        "(no detailed faces or clutter) for a post-production text band. "
        f"Depth of field, dark blurred background with colorful bokeh lights, rim lighting to highlight the subject.{action_suffix} "
        f"Hook words for mood only (do not render as text on the image): {text_clean}. "
        f"{_NO_TEXT_IN_IMAGE}"
    )


def build_thumbnail_prompt_free(visual_context: str, text_overlay: Optional[str] = None) -> str:
    """Free tier: UMA cena central (máx. complexidade), depth of field, bokeh, rim lighting."""
    if text_overlay and text_overlay.strip():
        return _build_prompt_with_typography(visual_context, text_overlay)
    central = _simplify_central_visual(visual_context or "")
    central = _reinforce_action_visual(central)
    action_suffix = _ACTION_SUFFIX if _has_action_word(central) else ""
    return (
        f"Cinematic YouTube thumbnail, high contrast, vibrant colors. "
        f"Central Visual (one simple scene only): {central}. {_ONE_SCENE_RULE} "
        f"Depth of field, dark blurred background with colorful bokeh lights, rim lighting to highlight the subject.{action_suffix} "
        "High contrast, viral YouTube thumbnail style, 8k resolution. "
        f"{_NO_TEXT_IN_IMAGE}"
    ).strip()


def build_thumbnail_prompt_pro(visual_context: str, text_overlay: Optional[str] = None) -> str:
    """Pro tier: UMA cena central (máx. complexidade), depth of field, bokeh, rim lighting."""
    if text_overlay and text_overlay.strip():
        return _build_prompt_with_typography(visual_context, text_overlay)
    central = _simplify_central_visual(visual_context or "")
    central = _reinforce_action_visual(central)
    action_suffix = _ACTION_SUFFIX if _has_action_word(central) else ""
    return (
        f"Cinematic YouTube thumbnail, high contrast, vibrant colors. "
        f"Central Visual (one simple scene only): {central}. {_ONE_SCENE_RULE} "
        f"Depth of field, dark blurred background with colorful bokeh lights, rim lighting to highlight the subject.{action_suffix} "
        "High-fidelity, cinematic composition, professional style transfer, "
        "photorealistic, 8k, dramatic lighting, viral YouTube thumbnail. "
        f"{_NO_TEXT_IN_IMAGE}"
    ).strip()


def _is_background_bright(img: "Image.Image", x: int, y: int, text_w: int, text_h: int) -> bool:
    """
    Analisa a luminosidade da região onde o texto será inserido usando ImageStat.
    Retorna True se o fundo for claro (requer stroke extra para contraste).
    """
    from PIL import ImageStat
    # Garantir que a região está dentro da imagem
    x1 = max(0, x - 20)
    y1 = max(0, y - 20)
    x2 = min(img.size[0], x + text_w + 40)
    y2 = min(img.size[1], y + text_h + 40)
    region = img.crop((x1, y1, x2, y2))
    stat = ImageStat.Stat(region)
    # Média de luminosidade (R+G+B)/3; > 128 = fundo claro
    mean_brightness = sum(stat.mean[:3]) / 3 if stat.mean else 0
    return mean_brightness > 128


def _data_url_to_image(data_url: str):
    """Decode data URL (image/png or image/jpeg) to PIL Image. Raises on invalid input."""
    if not data_url or not data_url.startswith("data:"):
        raise ImageGenerationError("Invalid image data URL.")
    try:
        header, b64 = data_url.split(",", 1)
        raw = base64.standard_b64decode(b64)
    except Exception as e:
        raise ImageGenerationError(f"Failed to decode image data URL: {e}") from e
    from PIL import Image
    try:
        return Image.open(io.BytesIO(raw)).convert("RGBA")
    except Exception as e:
        raise ImageGenerationError(f"Failed to open image: {e}") from e


def _get_safe_zone_anchor(
    width: int,
    height: int,
    position_mode: TextOverlayPosition,
    text_bbox_width: int,
    text_bbox_height: int,
) -> tuple[int, int]:
    """
    Retorna (x, y) do canto superior esquerdo da caixa do texto, respeitando a zona morta
    (últimos 20% largura, últimos 15% altura — onde o YouTube mostra a duração).
    Modos bottom_*: texto na faixa inferior (típico YouTube), evitando cobrir o rosto no terço superior.
    """
    pad_x = max(20, int(width * 0.04))
    pad_y = max(20, int(height * 0.05))
    max_x = int(width * (1 - DEAD_ZONE_WIDTH_RATIO)) - text_bbox_width
    # Topo máximo (y) do bloco de texto: o fundo do texto fica acima da zona de duração
    y_max_top = int(height * (1 - DEAD_ZONE_HEIGHT_RATIO)) - text_bbox_height
    margin_bottom = max(8, int(height * 0.025))
    y_bottom_band = max(pad_y, y_max_top - margin_bottom)

    if position_mode == "top_left":
        return pad_x, pad_y
    if position_mode == "top_right":
        return max(max_x - pad_x, pad_x), pad_y
    if position_mode == "bottom_left":
        return pad_x, y_bottom_band
    if position_mode == "bottom_center":
        x_left = pad_x
        x_right = int(width * (1 - DEAD_ZONE_WIDTH_RATIO)) - text_bbox_width - pad_x
        if x_right < x_left:
            x = x_left
        else:
            x = x_left + (x_right - x_left) // 2
        return x, y_bottom_band
    return pad_x, y_bottom_band


def _get_gradient_fill(
    gradient_type: Literal["highlight", "impact"],
    width: int,
    height: int,
) -> "Image.Image":
    """
    Retorna imagem de gradiente vertical para preenchimento de texto.
    highlight: White -> Yellow (destaque). impact: White -> Red (impacto).
    """
    from PIL import Image
    strip = Image.new("RGBA", (1, max(1, height)), (0, 0, 0, 0))
    for y in range(strip.size[1]):
        t = y / strip.size[1]
        if gradient_type == "highlight":
            r, g, b = 255, int(255 * (1 - t) + 218 * t), int(255 * (1 - t) + 0 * t)
        else:
            r, g, b = 255, int(255 * (1 - t) + 45 * t), int(255 * (1 - t) + 45 * t)
        strip.putpixel((0, y), (r, g, b, 255))
    return strip.resize((width, height), Image.Resampling.NEAREST)


def _draw_text_lines(
    overlay: "Image.Image",
    draw: "ImageDraw.ImageDraw",
    x: int,
    y: int,
    font: "ImageFont.FreeTypeFont",
    stroke_width: int,
    stroke_color: tuple,
    lines: list[str],
    line_colors: list[tuple],
    line_heights: list[int],
    line_spacing: int,
) -> None:
    """
    Desenha texto em linhas (máx 2 palavras/linha). Cores sólidas, sem gradiente.
    Sombra suave + contorno único.
    """
    shadow_offset = 6
    shadow_color = (0, 0, 0, 200)
    curr_y = y
    for i, line in enumerate(lines):
        fill = line_colors[min(i, len(line_colors) - 1)]
        # 1. Sombra
        draw.text((x + shadow_offset, curr_y + shadow_offset), line, font=font, fill=shadow_color)
        # 2. Texto com contorno
        _draw_word_stroke_fill(draw, x, curr_y, line, font, fill, stroke_color, stroke_width)
        curr_y += line_heights[i] + line_spacing


def _draw_word_stroke_fill(
    draw: "ImageDraw.ImageDraw",
    wx: int,
    y: int,
    word: str,
    font,
    fill: tuple,
    stroke_color: tuple,
    stroke_width: int,
) -> None:
    """Desenha uma palavra com contorno e preenchimento."""
    try:
        draw.text((wx, y), word, font=font, fill=fill, stroke_width=stroke_width, stroke_fill=stroke_color)
    except TypeError:
        for sdx, sdy in [(-2, -2), (-2, 0), (-2, 2), (0, -2), (0, 2), (2, -2), (2, 0), (2, 2),
                         (-1, -1), (-1, 1), (1, -1), (1, 1)]:
            draw.text((wx + sdx, y + sdy), word, font=font, fill=stroke_color)
        draw.text((wx, y), word, font=font, fill=fill)


def _overlay_preset_colors(
    preset: OverlayPreset,
    lines: list[str],
) -> tuple[list[tuple[int, int, int, int]], tuple[int, int, int, int], float]:
    """
    Retorna (line_colors, stroke_color, stroke_width_mult) para o preset.
    Usado pelo Auto-Fix do Thumbnail Auto-Score.
    """
    yellow = (255, 235, 0, 255)
    red = (255, 50, 50, 255)
    white = (255, 255, 255, 255)
    black = (0, 0, 0, 255)
    if preset == "dark_bg":
        return ([white] * len(lines), black, 1.0)
    if preset == "light_bg":
        return ([black] * len(lines), yellow, 1.2)
    if preset == "colorful":
        line_colors = [yellow] * len(lines)
        if len(lines) > 1:
            line_colors[-1] = red
        return (line_colors, black, 1.5)
    # default: viral amarelo/vermelho, contorno preto
    line_colors = []
    for i in range(len(lines)):
        line_colors.append(red if (i == len(lines) - 1 and len(lines) > 1) else yellow)
    return (line_colors, black, 1.0)


def _measure_overlay_block(
    font: "ImageFont.FreeTypeFont",
    font_size: int,
    lines: list[str],
) -> tuple[int, int, list[int], int]:
    """Largura máx., altura total, alturas por linha, line_spacing."""
    from PIL import Image, ImageDraw

    draw = ImageDraw.Draw(Image.new("RGB", (4, 4)))
    max_w = 0
    line_heights: list[int] = []
    for line in lines:
        try:
            bbox = draw.textbbox((0, 0), line, font=font)
            lw, lh = bbox[2] - bbox[0], bbox[3] - bbox[1]
        except AttributeError:
            lw, lh = draw.textsize(line, font=font)  # type: ignore[attr-defined]
        max_w = max(max_w, lw)
        line_heights.append(lh)
    line_spacing = int(font_size * 0.14) if len(lines) > 1 else 0
    total_h = sum(line_heights) + line_spacing * (len(lines) - 1)
    return max_w, total_h, line_heights, line_spacing


def _load_overlay_font(size: int):
    from PIL import ImageFont

    import os

    _fonts_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "fonts"))
    for path in (
        os.path.join(_fonts_dir, "BebasNeue-Regular.ttf"),
        "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSansNarrow-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "/System/Library/Fonts/SFNSDisplay.ttf",
    ):
        try:
            return ImageFont.truetype(path, size)
        except (OSError, IOError, TypeError):
            continue
    try:
        return ImageFont.load_default()
    except Exception:
        return ImageFont.load_default()


def apply_text_overlay_safe_zone(
    data_url: str,
    text: str,
    position_mode: TextOverlayPosition = "bottom_center",
    *,
    font_scale: float = 1.0,
    overlay_preset: OverlayPreset = "default",
) -> str:
    """
    Estampa o texto na imagem em zona segura (evita a zona morta do YouTube).
    Texto curto (máx. 4 palavras / 32 chars), fonte reduz se não couber — evita corte na direita.
    Padrão bottom_center: título na faixa inferior, longe do rosto (canto/centro conforme o modo).
    position_mode: bottom_center (padrão) | bottom_left | top_left | top_right
    font_scale: 1.0 = tamanho padrão; 0.9 = reduz 10%.
    overlay_preset: default | dark_bg | light_bg | colorful (Auto-Fix Thumbnail Auto-Score).
    Retorna novo data URL (PNG).
    """
    if not text or not text.strip():
        return data_url
    from PIL import Image, ImageDraw

    # Capa: frase curta legível; evita 2 linhas enormes com tipo gigante
    txt = _sanitize_overlay_text(text, max_chars=32, max_words=4)
    words = txt.split()
    if not words:
        return data_url
    lines: list[str] = []
    for i in range(0, len(words), 2):
        lines.append(" ".join(words[i : i + 2]))

    img = _data_url_to_image(data_url)
    w, h = img.size
    pad_x = max(20, int(w * 0.04))
    pad_y = max(20, int(h * 0.05))
    # Largura útil: até antes da zona de duração; faixa de texto ~36% altura (legível, ainda na banda inferior)
    max_text_width = max(100, int(w * (1 - DEAD_ZONE_WIDTH_RATIO) - 2 * pad_x - 8))
    max_text_height = max(64, int(h * 0.36) - max(8, int(h * 0.022)))

    # Tamanho base viral (legível); encolhe só se exceder largura/altura da faixa
    start_fs = max(34, min(160, int(h * 0.132 * font_scale)))
    min_size = 18
    font_size = start_fs
    while font_size >= min_size:
        font = _load_overlay_font(font_size)
        max_w, total_h, line_heights, line_spacing = _measure_overlay_block(font, font_size, lines)
        if max_w <= max_text_width and total_h <= max_text_height:
            break
        nxt = int(font_size * 0.9)
        font_size = nxt if nxt < font_size else font_size - 1
    else:
        font = _load_overlay_font(min_size)
        font_size = min_size
        max_w, total_h, line_heights, line_spacing = _measure_overlay_block(font, font_size, lines)

    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    line_colors, stroke_color, stroke_mult = _overlay_preset_colors(overlay_preset, lines)
    tw, th = max_w, total_h
    x, y = _get_safe_zone_anchor(w, h, position_mode, tw, th)
    # Bloco de texto não pode invadir a zona de duração (últimos 20% à direita)
    max_left_x = int(w * (1 - DEAD_ZONE_WIDTH_RATIO)) - pad_x - tw
    x = max(pad_x, min(x, max_left_x))
    y_top_max = int(h * (1 - DEAD_ZONE_HEIGHT_RATIO)) - th
    if position_mode in ("top_left", "top_right"):
        if y + th > h - int(h * DEAD_ZONE_HEIGHT_RATIO):
            y = max(pad_y, int(h * 0.02))
    else:
        y = min(y, y_top_max)
        y = max(y, pad_y)

    stroke_width = int(max(4, min(14, max(font_size, 1) // 12)) * stroke_mult)
    if overlay_preset == "default" and _is_background_bright(img, x, y, tw, th):
        stroke_width += 2
    _draw_text_lines(
        overlay,
        draw,
        x,
        y,
        font,
        stroke_width,
        stroke_color,
        lines,
        line_colors,
        line_heights,
        line_spacing,
    )
    out = Image.alpha_composite(img, overlay)
    # Converter para RGB para PNG (alguns clientes não aceitam RGBA)
    out_rgb = Image.new("RGB", out.size, (255, 255, 255))
    out_rgb.paste(out, mask=out.split()[3])
    buf = io.BytesIO()
    out_rgb.save(buf, format="PNG")
    buf.seek(0)
    b64 = base64.standard_b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{b64}"
