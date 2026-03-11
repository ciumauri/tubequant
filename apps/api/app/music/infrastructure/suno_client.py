"""
Cliente HTTP para a API Suno (docs.sunoapi.org).
Geração de música: create_task + get_record_info para polling.
Upload e Cover: upload_audio_file (file-stream) + create_cover_task (upload-cover).
"""
import logging
import time
from typing import Any, Optional

import httpx

logger = logging.getLogger(__name__)

SUNO_BASE_URL = "https://api.sunoapi.org"
CREATE_TASK_PATH = "/api/v1/generate"
RECORD_INFO_PATH = "/api/v1/generate/record-info"
UPLOAD_COVER_PATH = "/api/v1/generate/upload-cover"
# File upload (stream) usa host próprio (docs.sunoapi.org/file-upload-api/upload-file-stream)
FILE_UPLOAD_BASE = "https://sunoapiorg.redpandaai.co"
FILE_STREAM_UPLOAD_PATH = "/api/file-stream-upload"

# Limites de caracteres por modelo (Custom Mode)
STYLE_MAX_V4 = 200
TITLE_MAX_V4 = 80
STYLE_MAX_V4_5 = 1000
TITLE_MAX_V4_5 = 100


class SunoAPIError(Exception):
    """Erro na chamada à API Suno (rate limit, créditos, conteúdo, etc.)."""
    def __init__(self, message: str, code: Optional[int] = None, detail: Optional[str] = None):
        self.code = code
        self.detail = detail
        super().__init__(message)


class SunoClient:
    """
    Cliente para Suno API v1.
    Autenticação: Bearer token (SUNO_API_KEY).
    """

    def __init__(self, api_key: str, callback_url: str = "https://example.com/suno-callback", base_url: str = SUNO_BASE_URL):
        self.api_key = (api_key or "").strip()
        self.callback_url = (callback_url or "").strip() or "https://example.com/suno-callback"
        self.base_url = (base_url or SUNO_BASE_URL).rstrip("/")

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    def create_task(
        self,
        *,
        prompt: str,
        instrumental: bool = True,
        model: str = "V4",
        title: str = "TubeQuant Track",
        custom_mode: bool = True,
    ) -> str:
        """
        Cria uma tarefa de geração de música. Retorna task_id.
        Custom Mode instrumental: style (prompt) + title obrigatórios.
        Limites V4: style 200 chars, title 80 chars.
        """
        if not self.api_key:
            raise SunoAPIError("SUNO_API_KEY não configurada.")
        style_limit = STYLE_MAX_V4_5 if model.upper() in ("V4_5", "V4_5PLUS", "V4_5ALL", "V5") else STYLE_MAX_V4
        title_limit = TITLE_MAX_V4_5 if model.upper() in ("V4_5", "V4_5PLUS", "V5") else TITLE_MAX_V4
        style = (prompt or "").strip()[:style_limit]
        title_trim = (title or "TubeQuant Track").strip()[:title_limit]
        if not style:
            raise SunoAPIError("Prompt/style não pode ser vazio.")
        payload: dict[str, Any] = {
            "customMode": custom_mode,
            "instrumental": instrumental,
            "callBackUrl": self.callback_url,
            "model": model.upper(),
            "style": style,
            "title": title_trim,
        }
        if not instrumental:
            payload["prompt"] = (prompt or "").strip()[:5000]
        url = f"{self.base_url}{CREATE_TASK_PATH}"
        try:
            with httpx.Client(timeout=30.0) as client:
                resp = client.post(url, json=payload, headers=self._headers())
        except httpx.HTTPError as e:
            logger.exception("Suno create_task HTTP error")
            raise SunoAPIError(f"Falha ao conectar na API Suno: {e}") from e
        data = resp.json() if resp.content else {}
        code = data.get("code", resp.status_code)
        if code != 200:
            raise SunoAPIError(
                data.get("msg", "Erro ao criar tarefa Suno"),
                code=code,
                detail=data.get("msg"),
            )
        task_data = data.get("data") or {}
        task_id = task_data.get("taskId")
        if not task_id:
            raise SunoAPIError("Resposta Suno sem taskId", code=code)
        return task_id

    def get_record_info(self, task_id: str) -> dict[str, Any]:
        """
        Obtém status e resultado da tarefa (polling).
        Retorna dict com: status, suno_data (lista de { audio_url, image_url, duration, title, ... }), error_message.
        """
        if not self.api_key:
            raise SunoAPIError("SUNO_API_KEY não configurada.")
        url = f"{self.base_url}{RECORD_INFO_PATH}"
        try:
            with httpx.Client(timeout=15.0) as client:
                resp = client.get(url, params={"taskId": task_id}, headers=self._headers())
        except httpx.HTTPError as e:
            logger.exception("Suno get_record_info HTTP error")
            raise SunoAPIError(f"Falha ao conectar na API Suno: {e}") from e
        data = resp.json() if resp.content else {}
        code = data.get("code", resp.status_code)
        if code != 200:
            raise SunoAPIError(
                data.get("msg", "Erro ao consultar tarefa Suno"),
                code=code,
                detail=data.get("msg"),
            )
        inner = data.get("data") or {}
        status = inner.get("status", "PENDING")
        response_block = inner.get("response") or {}
        suno_data = response_block.get("sunoData") or []
        # Normalizar nomes (API usa audioUrl, docs às vezes audio_url)
        tracks = []
        for item in suno_data:
            tracks.append({
                "id": item.get("id"),
                "audio_url": item.get("audioUrl") or item.get("audio_url"),
                "stream_audio_url": item.get("streamAudioUrl") or item.get("stream_audio_url"),
                "image_url": item.get("imageUrl") or item.get("image_url"),
                "title": item.get("title") or item.get("modelName") or "Track",
                "duration": item.get("duration"),
                "tags": item.get("tags"),
            })
        return {
            "status": status,
            "task_id": inner.get("taskId") or task_id,
            "suno_data": tracks,
            "error_code": inner.get("errorCode"),
            "error_message": inner.get("errorMessage"),
        }

    def wait_for_completion(
        self,
        task_id: str,
        *,
        max_wait_seconds: float = 300,
        poll_interval: float = 10,
    ) -> dict[str, Any]:
        """
        Polling até status SUCCESS ou falha. Retorna o mesmo formato de get_record_info.
        """
        start = time.monotonic()
        while (time.monotonic() - start) < max_wait_seconds:
            info = self.get_record_info(task_id)
            status = info.get("status", "PENDING")
            if status == "SUCCESS":
                return info
            if status in ("GENERATE_AUDIO_FAILED", "CREATE_TASK_FAILED", "SENSITIVE_WORD_ERROR", "CALLBACK_EXCEPTION"):
                raise SunoAPIError(
                    info.get("error_message") or f"Geração Suno falhou: {status}",
                    code=info.get("error_code"),
                )
            time.sleep(poll_interval)
        raise SunoAPIError(f"Timeout aguardando conclusão da tarefa Suno (task_id={task_id})")

    def upload_audio_file(self, file_bytes: bytes, filename: str = "audio.mp3") -> str:
        """
        Envia áudio via File Stream (multipart/form-data) para a Suno.
        Recomendado para 1–10MB; obrigatório para ficheiros >10MB. Limite geral ~8 min.
        Retorna a URL do arquivo (uploadUrl) para use em create_cover_task.
        """
        if not self.api_key:
            raise SunoAPIError("SUNO_API_KEY não configurada.")
        url = f"{FILE_UPLOAD_BASE.rstrip('/')}{FILE_STREAM_UPLOAD_PATH}"
        headers = {"Authorization": f"Bearer {self.api_key}"}
        timeout = 90.0 if len(file_bytes) > 10 * 1024 * 1024 else 60.0
        try:
            with httpx.Client(timeout=timeout) as client:
                files = {"file": (filename, file_bytes)}
                data = {"uploadPath": "music/remix", "fileName": filename}
                resp = client.post(url, files=files, data=data, headers=headers)
        except httpx.HTTPError as e:
            logger.exception("Suno upload_audio_file HTTP error")
            raise SunoAPIError(f"Falha ao enviar áudio para Suno: {e}") from e

        try:
            result = resp.json() if resp.content else {}
        except Exception:
            result = {}
            if resp.content:
                logger.warning("Suno upload response not JSON: status=%s body=%s", resp.status_code, resp.text[:500])

        def _err_msg(fallback: str = "Erro no upload do áudio") -> str:
            for key in ("msg", "message", "error", "detail", "error_message", "errMsg"):
                val = result.get(key)
                if val and isinstance(val, str) and val.strip():
                    return val.strip()
            if isinstance(result.get("data"), dict):
                for key in ("msg", "message", "error", "detail"):
                    val = result["data"].get(key)
                    if val and isinstance(val, str) and val.strip():
                        return val.strip()
            if resp.text and len(resp.text) < 500:
                return resp.text.strip()
            if resp.text:
                return f"{fallback} (HTTP {resp.status_code}; resposta: {resp.text[:200].strip()!r})"
            return f"{fallback} (HTTP {resp.status_code})"

        code = result.get("code", result.get("success", resp.status_code))
        if resp.status_code != 200 or (isinstance(code, int) and code != 200):
            msg = _err_msg()
            logger.warning("Suno upload_audio_file failed: status=%s code=%s result=%s body=%s", resp.status_code, code, result, resp.text[:300] if resp.text else "")
            raise SunoAPIError(msg, code=code if isinstance(code, int) else None, detail=msg)

        data_block = result.get("data") or result
        upload_url = data_block.get("downloadUrl") or data_block.get("uploadUrl") or data_block.get("url")
        if not upload_url:
            msg = _err_msg("Resposta do upload sem URL do arquivo.")
            logger.warning("Suno upload response missing URL: result=%s", result)
            raise SunoAPIError("Resposta do upload sem URL do arquivo.", detail=msg)
        return upload_url

    def create_cover_task(
        self,
        *,
        upload_url: str,
        style: str,
        title: str = "TubeQuant Remix",
        instrumental: bool = True,
        model: str = "V4",
        prompt: str = "",
        custom_mode: bool = True,
        audio_weight: float = 0.65,
    ) -> str:
        """
        Cria tarefa de cover/remix a partir de um áudio enviado (uploadUrl).
        Retorna task_id. Use get_record_info / wait_for_completion para o resultado.
        """
        if not self.api_key:
            raise SunoAPIError("SUNO_API_KEY não configurada.")
        style_limit = STYLE_MAX_V4_5 if model.upper() in ("V4_5", "V4_5PLUS", "V4_5ALL", "V5") else STYLE_MAX_V4
        title_limit = TITLE_MAX_V4_5 if model.upper() in ("V4_5", "V4_5PLUS", "V5") else TITLE_MAX_V4
        style_val = (style or "instrumental").strip()[:style_limit]
        title_val = (title or "TubeQuant Remix").strip()[:title_limit]
        if (style or "").strip() and len((style or "").strip()) > style_limit:
            logger.info("Suno create_cover_task: style truncado a %d chars (model=%s)", style_limit, model)
        payload: dict[str, Any] = {
            "uploadUrl": upload_url,
            "customMode": custom_mode,
            "instrumental": instrumental,
            "callBackUrl": self.callback_url,
            "model": model.upper(),
            "style": style_val,
            "title": title_val,
            "audioWeight": max(0.0, min(1.0, audio_weight)),
        }
        if not instrumental and (prompt or "").strip():
            payload["prompt"] = (prompt or "").strip()[:5000]
        url = f"{self.base_url}{UPLOAD_COVER_PATH}"
        try:
            with httpx.Client(timeout=30.0) as client:
                resp = client.post(url, json=payload, headers=self._headers())
        except httpx.HTTPError as e:
            logger.exception("Suno create_cover_task HTTP error")
            raise SunoAPIError(f"Falha ao conectar na API Suno: {e}") from e
        try:
            data = resp.json() if resp.content else {}
        except Exception:
            data = {}
        code = data.get("code", resp.status_code)
        if code != 200:
            msg = (
                data.get("msg") or data.get("message") or resp.text[:300]
                if getattr(resp, "text", None) else "Erro ao criar tarefa de cover Suno"
            )
            if not isinstance(msg, str) or not msg.strip():
                msg = f"Erro ao criar tarefa de cover Suno (code={code}, status HTTP={resp.status_code})"
            logger.warning("Suno create_cover_task failed: code=%s status=%s msg=%s data=%s", code, resp.status_code, msg, data)
            raise SunoAPIError(msg.strip(), code=code if isinstance(code, int) else None, detail=msg.strip())
        task_data = data.get("data") or {}
        task_id = task_data.get("taskId")
        if not task_id:
            raise SunoAPIError("Resposta Suno sem taskId", code=code)
        return task_id
