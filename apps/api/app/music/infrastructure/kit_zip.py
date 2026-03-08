"""
Montagem do ZIP do Kit de Produção: MP3s (baixados das URLs) + SEO.txt + YOUTUBE_READY.txt.
"""
import io
import re
import zipfile
from typing import Any

import httpx


def _safe_filename(name: str, fallback: str = "track") -> str:
    """Nome de arquivo seguro para o ZIP (sem path, sem caracteres inválidos)."""
    if not (name or "").strip():
        return fallback
    s = re.sub(r"[^\w\s\-\.]", "", (name or "").strip())
    s = re.sub(r"\s+", "_", s).strip("._") or fallback
    return s[:80] or fallback


def build_kit_zip(
    tracks: list[dict[str, Any]],
    youtube_ready_txt: str,
    seo_txt: str,
    album_title: str = "Mix 2026",
    *,
    timeout_seconds: float = 60.0,
    _http_client: httpx.Client | None = None,
) -> bytes:
    """
    Baixa os áudios das URLs das faixas e monta um ZIP com:
    - track_01_Titulo.mp3, track_02_..., ...
    - YOUTUBE_READY.txt
    - SEO.txt

    :param tracks: Lista de dicts com 'audio_url' e opcionalmente 'title'
    :param youtube_ready_txt: Conteúdo do arquivo YOUTUBE_READY.txt
    :param seo_txt: Conteúdo do arquivo SEO.txt
    :param album_title: Usado no nome do ZIP (sanitizado)
    :param timeout_seconds: Timeout por request de download
    :param _http_client: Injetável para testes
    :returns: Bytes do arquivo ZIP
    """
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        # Arquivos de texto
        zf.writestr("YOUTUBE_READY.txt", (youtube_ready_txt or "").encode("utf-8"))
        zf.writestr("SEO.txt", (seo_txt or "").encode("utf-8"))

        # MP3s
        client = _http_client or httpx.Client(timeout=timeout_seconds)
        try:
            for i, t in enumerate(tracks):
                url = (t.get("audio_url") or "").strip()
                if not url:
                    continue
                title = t.get("title") or f"Track {i + 1}"
                base = _safe_filename(str(title), f"track_{i + 1:02d}")
                filename = f"{i + 1:02d}_{base}.mp3"
                try:
                    r = client.get(url)
                    r.raise_for_status()
                    zf.writestr(filename, r.content)
                except httpx.HTTPError:
                    # Incluir arquivo vazio ou pular? Preferir pular para não quebrar o ZIP
                    pass
        finally:
            if _http_client is None:
                client.close()

    buf.seek(0)
    return buf.read()
