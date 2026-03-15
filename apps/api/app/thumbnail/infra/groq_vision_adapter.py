"""
Adapter Groq Vision (Llama 4 Scout) para análise de imagens.
Usado pelo Thumbnail Auto-Score: auditoria de legibilidade, contraste e CTR.
API key BYOK: recebida por parâmetro (config LLM do usuário).
"""
import json
import logging
from typing import Any

logger = logging.getLogger(__name__)

GROQ_VISION_MODEL = "meta-llama/llama-4-scout-17b-16e-instruct"
GROQ_BASE_URL = "https://api.groq.com/openai/v1"


class GroqVisionAdapter:
    """Chama Groq Vision para analisar uma imagem com um prompt e retorna JSON."""

    def __init__(self, api_key: str):
        self.api_key = (api_key or "").strip()
        if not self.api_key:
            raise ValueError("Groq API key é obrigatória (BYOK)")

    def analyze_image(self, image_data_url: str, prompt: str) -> dict[str, Any]:
        """
        Envia a imagem (data URL base64) e o prompt para o modelo de visão.
        Retorna o conteúdo parseado como dict (espera-se JSON no content).
        """
        if not image_data_url or not image_data_url.startswith("data:"):
            raise ValueError("image_data_url deve ser um data URL (data:image/...;base64,...)")

        from openai import OpenAI

        client = OpenAI(api_key=self.api_key, base_url=GROQ_BASE_URL)

        response = client.chat.completions.create(
            model=GROQ_VISION_MODEL,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": image_data_url}},
                    ],
                }
            ],
            max_tokens=1024,
            temperature=0.3,
            response_format={"type": "json_object"},
        )
        content = (response.choices[0].message.content or "").strip()
        if not content:
            return {}
        try:
            return json.loads(content)
        except json.JSONDecodeError as e:
            logger.warning("Groq Vision retornou conteúdo não-JSON: %s", e)
            return {"raw": content}

    def suggest_text(self, image_data_url: str, prompt: str) -> str:
        """
        Envia imagem + prompt e retorna a resposta em texto livre (sem JSON).
        Usado pelo Pivot: Groq sugere um novo image prompt com base no feedback.
        """
        if not image_data_url or not image_data_url.startswith("data:"):
            raise ValueError("image_data_url deve ser um data URL (data:image/...;base64,...)")

        from openai import OpenAI

        client = OpenAI(api_key=self.api_key, base_url=GROQ_BASE_URL)
        response = client.chat.completions.create(
            model=GROQ_VISION_MODEL,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": image_data_url}},
                    ],
                }
            ],
            max_tokens=1024,
            temperature=0.4,
        )
        return (response.choices[0].message.content or "").strip()
