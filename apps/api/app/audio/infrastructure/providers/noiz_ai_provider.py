"""
Provider Noiz.ai para TTS.
API: https://noiz.ai/v1
Docs: https://docs.noiz.ai/api-documentation/voices
Auth: Authorization header com API Key
"""
import logging
import os
import re
from typing import Any, Dict, List, Optional, Tuple

import httpx

from app.audio.domain import IAudioProvider, AudioProviderError
from app.audio.utils import ensure_audio_output_dir, get_noiz_proxy

logger = logging.getLogger(__name__)

NOIZ_BASE_URL = "https://noiz.ai/v1"
# Docs: https://docs.noiz.ai/api-documentation/text-to-speech
NOIZ_TTS_PATH = "/text-to-speech"


DEFAULT_VOICE_ID = "883b6b7c"  # The Mentor (Alex) — inglês

# Paginação: skip = número da página (0-based), limit = itens por página (docs.noiz.ai)
_NOIZ_VOICES_PAGE_LIMIT = 100

_NOIZ_BCP_LIKE = re.compile(
    r"\b(pt-br|pt_br|en-us|en-gb|en_us|en_gb|[a-z]{2}-[a-z]{2}|[a-z]{2})\b",
    re.I,
)


def _normalize_lang_code(val: str) -> str:
    return str(val).strip().lower().replace("_", "-")


def _language_from_labels(text: str) -> Optional[str]:
    """Infere código de idioma a partir de labels ou nome (API nem sempre envia `language`)."""
    if not text or not str(text).strip():
        return None
    low = str(text).lower()
    if "pt-br" in low or "pt_br" in low or "pt br" in low:
        return "pt-br"
    if ("brasil" in low or "brazil" in low) and ("português" in low or "portuguese" in low):
        return "pt-br"
    if "português" in low or "portuguese" in low:
        return "pt"
    if "english" in low:
        return "en"
    if "spanish" in low or "español" in low:
        return "es"
    if "french" in low or "français" in low:
        return "fr"
    if "german" in low or "deutsch" in low:
        return "de"
    if "italian" in low or "italiano" in low:
        return "it"
    if "japanese" in low or "日本" in text:
        return "ja"
    if "chinese" in low or "中文" in text:
        return "zh"
    if "korean" in low or "한국" in text:
        return "ko"
    if "hindi" in low:
        return "hi"
    m = _NOIZ_BCP_LIKE.search(low)
    if m:
        return _normalize_lang_code(m.group(1))
    return None


def _extract_noiz_voice_language(v: Dict[str, Any], labels_str: Optional[str]) -> Optional[str]:
    for key in ("language", "locale", "lang", "language_code"):
        raw = v.get(key)
        if isinstance(raw, str) and raw.strip():
            return _normalize_lang_code(raw)
    meta = v.get("meta")
    if isinstance(meta, dict):
        for key in ("language", "locale", "lang", "language_code"):
            raw = meta.get(key)
            if isinstance(raw, str) and raw.strip():
                return _normalize_lang_code(raw)
    if labels_str:
        guessed = _language_from_labels(labels_str)
        if guessed:
            return guessed
    display = v.get("display_name")
    if isinstance(display, str) and display.strip():
        guessed = _language_from_labels(display)
        if guessed:
            return guessed
    return None


def _parse_noiz_voices_page(payload: Any) -> Tuple[List[Dict[str, Any]], Optional[int]]:
    """Extrai lista de vozes e total_count da resposta JSON da API Noiz."""
    if not isinstance(payload, dict):
        return [], None
    data = payload.get("data")
    if not isinstance(data, dict):
        return [], None
    raw = data.get("voices") or []
    total = data.get("total_count")
    if isinstance(total, str) and total.isdigit():
        total = int(total)
    elif total is not None:
        try:
            total = int(total)
        except (TypeError, ValueError):
            total = None
    out: List[Dict[str, Any]] = []
    for v in raw:
        if not isinstance(v, dict):
            continue
        vid = v.get("voice_id")
        if vid is None:
            vid = v.get("id")
        if vid is None:
            continue
        vid_str = str(vid).strip()
        if not vid_str:
            continue
        name = (v.get("display_name") or v.get("name") or vid_str).strip() or vid_str
        vtype = (v.get("voice_type") or "built-in").strip()
        entry: Dict[str, Any] = {"id": vid_str, "name": name, "type": vtype}
        labels = v.get("labels")
        labels_s = str(labels).strip() if labels else None
        if labels_s:
            entry["labels"] = labels_s
        lang = _extract_noiz_voice_language(v, labels_s)
        if lang:
            entry["language"] = lang
        out.append(entry)
    return out, total


def fetch_all_noiz_voices(api_key: str) -> List[Dict[str, Any]]:
    """
    Lista todas as vozes built-in e custom da conta via GET /v1/voices (paginado).
    Ver https://docs.noiz.ai/api-documentation/voices
    """
    key = (api_key or "").strip()
    if not key:
        return []

    proxy = get_noiz_proxy()
    timeout = httpx.Timeout(60.0, connect=20.0)
    seen: set[str] = set()
    merged: List[Dict[str, Any]] = []

    def fetch_voice_type(voice_type: str) -> None:
        nonlocal merged
        page = 0
        type_fetched = 0
        while True:
            params = {
                "voice_type": voice_type,
                "skip": page,
                "limit": _NOIZ_VOICES_PAGE_LIMIT,
            }
            resp = None
            for try_proxy in ([proxy] if proxy else [None]) + ([None] if proxy else []):
                try:
                    with httpx.Client(timeout=timeout, proxy=try_proxy, trust_env=True) as client:
                        resp = client.get(
                            f"{NOIZ_BASE_URL}/voices",
                            headers={"Authorization": key},
                            params=params,
                        )
                    break
                except (httpx.ReadTimeout, httpx.ConnectTimeout) as e:
                    if try_proxy:
                        logger.warning("Noiz /voices timeout com proxy, tentando sem: %s", e)
                    else:
                        logger.error("Noiz /voices falhou: %s", e)
                        raise
                except httpx.HTTPError as e:
                    logger.error("Noiz /voices HTTP: %s", e)
                    raise

            if resp is None:
                break
            if resp.status_code == 401:
                raise AudioProviderError(
                    "API key do Noiz.ai inválida ou expirada.",
                    provider="noiz_ai",
                    status_code=401,
                )
            if resp.status_code != 200:
                logger.warning(
                    "Noiz /voices voice_type=%s page=%s status=%s body=%s",
                    voice_type,
                    page,
                    resp.status_code,
                    (resp.text or "")[:300],
                )
                break
            try:
                body = resp.json()
            except ValueError:
                break
            batch, total_count = _parse_noiz_voices_page(body)
            if not batch:
                break
            for item in batch:
                vid = item["id"]
                if vid in seen:
                    continue
                seen.add(vid)
                merged.append(item)
            type_fetched += len(batch)
            if total_count is not None and type_fetched >= total_count:
                break
            if len(batch) < _NOIZ_VOICES_PAGE_LIMIT:
                break
            page += 1

    for vt in ("built-in", "custom"):
        try:
            fetch_voice_type(vt)
        except AudioProviderError:
            raise
        except Exception as e:
            logger.exception("Erro ao listar vozes Noiz (%s): %s", vt, e)

    # built-in primeiro (type), depois nome
    def sort_key(x: Dict[str, Any]) -> Tuple[int, str]:
        t = (x.get("type") or "").lower()
        pref = 0 if t == "built-in" else 1
        return (pref, (x.get("name") or x.get("id") or "").lower())

    merged.sort(key=sort_key)
    return merged


class NoizAIProvider(IAudioProvider):
    """Geração de áudio via Noiz.ai API."""

    def generate_audio(
        self,
        text: str,
        credentials: dict,
        settings: dict,
        output_path: str,
    ) -> str:
        """
        Gera áudio via Noiz.ai.
        Credenciais: api_key
        Settings: voice_id, speed
        """
        api_key = (credentials.get("api_key") or "").strip()
        if not api_key:
            raise AudioProviderError("API key do Noiz.ai não configurada.", provider="noiz_ai")

        voice_id = (settings.get("voice_id") or "").strip()
        speed = float(settings.get("speed", 1.0))

        if not voice_id:
            voice_id = DEFAULT_VOICE_ID

        proxy = get_noiz_proxy()
        timeout = httpx.Timeout(120.0, connect=30.0)
        url = f"{NOIZ_BASE_URL}{NOIZ_TTS_PATH}"
        files = {
            "text": (None, text),
            "voice_id": (None, voice_id),
            "speed": (None, str(speed)),
            "output_format": (None, "mp3"),
        }
        headers = {"Authorization": api_key}

        resp = None
        for try_proxy in ([proxy] if proxy else [None]) + ([None] if proxy else []):
            try:
                with httpx.Client(timeout=timeout, proxy=try_proxy, trust_env=True) as client:
                    resp = client.post(url, files=files, headers=headers)
                break
            except (httpx.ReadTimeout, httpx.ConnectTimeout) as e:
                if try_proxy:
                    logger.warning("Noiz.ai timeout com proxy, tentando sem proxy")
                else:
                    raise AudioProviderError(
                        f"Falha ao conectar na API Noiz.ai: {e}",
                        provider="noiz_ai",
                    ) from e
            except httpx.HTTPError as e:
                raise AudioProviderError(
                    f"Falha ao conectar na API Noiz.ai: {e}",
                    provider="noiz_ai",
                ) from e

        if resp is None:
            raise AudioProviderError("Falha ao conectar na API Noiz.ai.", provider="noiz_ai")

        if resp.status_code != 200:
            detail = resp.text[:500] if resp.text else "Erro desconhecido"
            if resp.status_code == 401:
                detail = "API key inválida ou expirada."
            elif resp.status_code == 429:
                detail = "Limite de cota atingido. Tente novamente mais tarde."
            raise AudioProviderError(
                f"Noiz.ai retornou {resp.status_code}: {detail}",
                provider="noiz_ai",
                status_code=resp.status_code,
            )

        ensure_audio_output_dir(os.path.dirname(output_path) or ".")
        with open(output_path, "wb") as f:
            f.write(resp.content)

        return os.path.abspath(output_path)
