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
from typing import Optional

logger = logging.getLogger(__name__)

DEFAULT_SIZE = "16:9"

# Modelos de geração de imagem — IDs conforme lista da API (ai.google.dev)
# Free: Nano Banana 2 (Gemini 3.1 Flash Image) — modelos generativos multimodais
# Pro:  Nano Banana Pro (Gemini 3 Pro Image)
MODEL_IMAGE_FREE = "gemini-3.1-flash-image-preview"   # Nano Banana 2
MODEL_IMAGE_PRO = "gemini-3-pro-image-preview"        # Nano Banana Pro
MODEL_NANO_BANANA_2 = MODEL_IMAGE_FREE
MODEL_NANO_BANANA_PRO = MODEL_IMAGE_PRO

# Fallback quando Nano Banana tem cota 0: Imagen 4 (0/25 RPD na conta free)
# Ref: https://ai.google.dev/gemini-api/docs/imagen
MODEL_IMAGEN_4_FAST = "imagen-4.0-fast-generate-001"   # Imagen 4 Fast Generate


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
                        "Geração de imagem (Imagen) está disponível apenas em planos pagos na sua conta. "
                        "Ative o faturamento em https://ai.dev/projects ou use uma chave com cota gratuita."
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
            "Geração de imagem (Imagen) está disponível apenas em planos pagos na sua conta. "
            "Ative o faturamento em https://ai.dev/projects ou use uma chave com cota gratuita."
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
    return model in (MODEL_IMAGE_FREE, MODEL_IMAGE_PRO) or "gemini" in (model or "").lower() and "image" in (model or "").lower()


def _generate_via_imagen(
    prompt: str,
    *,
    api_key: str,
    aspect_ratio: str = "16:9",
    model: str = MODEL_IMAGEN_4_FAST,
) -> str:
    """
    Gera imagem via Imagen 4 (generate_images). Usado como fallback quando Nano Banana tem cota 0.
    Retorna data URL. Levanta ImageGenerationError em falha.
    """
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)
    if not hasattr(client.models, "generate_images"):
        raise ImageGenerationError(
            "Fallback Imagen 4 requer SDK com generate_images. Atualize: pip install -U google-genai"
        )
    # aspect_ratio: 1:1, 3:4, 4:3, 9:16, 16:9
    ar = aspect_ratio if aspect_ratio in ("1:1", "3:4", "4:3", "9:16", "16:9") else "16:9"
    config = types.GenerateImagesConfig(
        number_of_images=1,
        aspect_ratio=ar,
    )
    response = client.models.generate_images(
        model=model,
        prompt=prompt[:8000],
        config=config,
    )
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
    model: str = MODEL_IMAGE_FREE,
    aspect_ratio: str = "16:9",
) -> str:
    """
    Gera imagem pela API oficial do Google (Gemini / Nano Banana) com a chave do usuário (BYOK).
    Se Nano Banana retornar cota 0 (limite 0), tenta fallback com Imagen 4 Fast (25 RPD na conta free).
    Retorna data URL para exibição no frontend.
    Em falha, levanta ImageGenerationError com mensagem clara (chave, quota, modelo, etc.).
    """
    key = (api_key or "").strip()
    if not key:
        raise ImageGenerationError(
            "Configure o Gemini nas configurações de LLM (sua API key) para gerar thumbnails."
        )

    try:
        from google import genai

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
    except ImageGenerationError as e:
        # Fallback: se Nano Banana tem cota 0, tentar Imagen 4 (0/25 RPD)
        if _is_nano_banana_model(model) and _is_no_quota_error(getattr(e, "message", str(e))):
            try:
                logger.info("Nano Banana sem cota (limite 0), usando fallback Imagen 4 Fast.")
                return _generate_via_imagen(
                    prompt,
                    api_key=key,
                    aspect_ratio=aspect_ratio,
                    model=MODEL_IMAGEN_4_FAST,
                )
            except ImageGenerationError:
                raise
            except Exception as img_err:
                logger.exception("Fallback Imagen 4 failed: %s", img_err)
                api_msg = _extract_api_error_message(img_err)
                raise ImageGenerationError(
                    api_msg or "Imagen 4 (fallback) falhou. Verifique cota em https://ai.dev/rate-limit."
                )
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
            msg = "Limite de uso da API Gemini atingido. Tente mais tarde ou use outra chave."
        elif "404" in msg or "not found" in msg.lower():
            msg = "Modelo de imagem não disponível. Use o tier Free ou verifique a documentação do Gemini."
        # Fallback: 429/limit 0 com Nano Banana → tentar Imagen 4 (25 RPD)
        if _is_nano_banana_model(model) and _is_no_quota_error(msg):
            try:
                logger.info("Nano Banana sem cota (limite 0), usando fallback Imagen 4 Fast.")
                return _generate_via_imagen(
                    prompt,
                    api_key=key,
                    aspect_ratio=aspect_ratio,
                    model=MODEL_IMAGEN_4_FAST,
                )
            except ImageGenerationError:
                raise
            except Exception as img_err:
                logger.exception("Fallback Imagen 4 failed: %s", img_err)
                api_msg = _extract_api_error_message(img_err)
                raise ImageGenerationError(
                    api_msg or "Imagen 4 (fallback) falhou. Verifique cota em https://ai.dev/rate-limit."
                )
        raise ImageGenerationError(msg)


def call_nano_banana(
    prompt: str,
    *,
    model: str = MODEL_IMAGE_FREE,
    image_size: str = DEFAULT_SIZE,
    num: int = 1,
    api_key: Optional[str] = None,
) -> str:
    """
    Gera imagem via API oficial Google (BYOK). Mantido o nome por compatibilidade.
    Levanta ImageGenerationError em falha (mensagem adequada para exibir ao usuário).
    """
    return generate_image_via_gemini(
        prompt,
        api_key=api_key or "",
        model=model,
        aspect_ratio=image_size or DEFAULT_SIZE,
    )


def build_thumbnail_prompt_free(prompt_base: str) -> str:
    """Prompt direto para tier Free: clareza e alto contraste."""
    return (
        f"{prompt_base}. "
        "High contrast, clear text, viral YouTube thumbnail style, 8k resolution."
    ).strip()


def build_thumbnail_prompt_pro(prompt_base: str) -> str:
    """Prompt Pro: high-fidelity, composition and style, nível cinematográfico."""
    return (
        f"{prompt_base}. "
        "High-fidelity, cinematic composition, professional style transfer, "
        "photorealistic, 8k, dramatic lighting, viral YouTube thumbnail."
    ).strip()
