"""Cliente HTTP para RunPod (Serverless v2 + REST Pods)."""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional

import httpx

logger = logging.getLogger(__name__)


class RunPodClientError(RuntimeError):
    pass


class RunPodClient:
    def __init__(
        self,
        *,
        api_key: str,
        rest_base_url: str = "https://rest.runpod.io/v1",
        serverless_base_url: str = "https://api.runpod.ai/v2",
    ) -> None:
        key = (api_key or "").strip()
        if not key:
            raise RunPodClientError("RUNPOD_API_KEY não configurada.")
        self._api_key = key
        self._rest = rest_base_url.rstrip("/")
        self._serverless = serverless_base_url.rstrip("/")
        self._headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    def serverless_run(
        self,
        endpoint_id: str,
        input_payload: Dict[str, Any],
        *,
        webhook: Optional[str] = None,
        timeout: float = 90.0,
    ) -> Dict[str, Any]:
        eid = (endpoint_id or "").strip()
        if not eid:
            raise RunPodClientError("RUNPOD_SERVERLESS_ENDPOINT_ID não configurado.")
        url = f"{self._serverless}/{eid}/run"
        body: Dict[str, Any] = {"input": input_payload}
        if webhook:
            body["webhook"] = webhook
        try:
            with httpx.Client(timeout=timeout) as client:
                r = client.post(url, headers=self._headers, json=body)
        except httpx.RequestError as e:
            raise RunPodClientError(f"RunPod /run rede: {e}") from e
        if r.status_code >= 400:
            raise RunPodClientError(f"RunPod /run HTTP {r.status_code}: {r.text[:500]}")
        try:
            data = r.json()
        except Exception as e:
            raise RunPodClientError(f"RunPod /run resposta inválida: {e}") from e
        logger.info("RunPod serverless job enfileirado: id=%s", data.get("id"))
        return data

    def create_pod_from_template(self, template_id: str, *, name: str = "tubequant-video") -> Dict[str, Any]:
        tid = (template_id or "").strip()
        if not tid:
            raise RunPodClientError("RUNPOD_POD_TEMPLATE_ID não configurado.")
        url = f"{self._rest}/pods"
        payload = {"templateId": tid, "name": name}
        try:
            with httpx.Client(timeout=120.0) as client:
                r = client.post(url, headers=self._headers, json=payload)
        except httpx.RequestError as e:
            raise RunPodClientError(f"RunPod POST /pods rede: {e}") from e
        if r.status_code >= 400:
            raise RunPodClientError(f"RunPod POST /pods HTTP {r.status_code}: {r.text[:500]}")
        try:
            return r.json()
        except Exception as e:
            raise RunPodClientError(f"RunPod POST /pods JSON: {e}") from e

    def start_pod(self, pod_id: str, timeout: float = 60.0) -> None:
        url = f"{self._rest}/pods/{pod_id}/start"
        try:
            with httpx.Client(timeout=timeout) as client:
                r = client.post(url, headers=self._headers)
        except httpx.RequestError as e:
            raise RunPodClientError(f"RunPod start pod rede: {e}") from e
        if r.status_code >= 400:
            raise RunPodClientError(f"RunPod POST /pods/{{id}}/start HTTP {r.status_code}: {r.text[:500]}")

    def get_pod(self, pod_id: str, timeout: float = 30.0) -> Dict[str, Any]:
        url = f"{self._rest}/pods/{pod_id}"
        try:
            with httpx.Client(timeout=timeout) as client:
                r = client.get(url, headers=self._headers)
        except httpx.RequestError as e:
            raise RunPodClientError(f"RunPod GET pod rede: {e}") from e
        if r.status_code >= 400:
            raise RunPodClientError(f"RunPod GET /pods/{{id}} HTTP {r.status_code}: {r.text[:500]}")
        try:
            return r.json()
        except Exception as e:
            raise RunPodClientError(f"RunPod GET pod JSON: {e}") from e

    def delete_pod(self, pod_id: str, timeout: float = 60.0) -> None:
        url = f"{self._rest}/pods/{pod_id}"
        with httpx.Client(timeout=timeout) as client:
            r = client.delete(url, headers=self._headers)
        if r.status_code not in (200, 204):
            logger.warning("RunPod DELETE /pods/%s → HTTP %s %s", pod_id, r.status_code, r.text[:200])
