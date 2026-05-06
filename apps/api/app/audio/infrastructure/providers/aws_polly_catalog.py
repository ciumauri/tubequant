"""
Catálogo de vozes AWS Polly via DescribeVoices (todas as línguas da região).
Docs: https://docs.aws.amazon.com/polly/latest/dg/API_DescribeVoices.html
"""
import logging
from typing import Any, Dict, List, Optional, Set

from app.audio.domain import AudioProviderError

logger = logging.getLogger(__name__)

_ENGINE_LABELS = {
    "generative": "Generative",
    "neural": "Neural",
    "standard": "Standard",
    "long-form": "Long-form",
}


def fetch_all_polly_voices(access_key: str, secret_key: str, region: str) -> Dict[str, Any]:
    """
    Lista todas as vozes disponíveis na região (paginação NextToken).
    Retorna {"voices": [...], "engines": [{"id", "name"}, ...]}.
    """
    key = (access_key or "").strip()
    secret = (secret_key or "").strip()
    reg = (region or "us-east-1").strip() or "us-east-1"
    if not key or not secret:
        return {"voices": [], "engines": []}

    try:
        import boto3
        from botocore.exceptions import BotoCoreError, ClientError
    except ImportError:
        raise AudioProviderError(
            "boto3 não instalado. Execute: pip install boto3",
            provider="aws_polly",
        )

    polly = boto3.client(
        "polly",
        aws_access_key_id=key,
        aws_secret_access_key=secret,
        region_name=reg,
    )

    raw_voices: List[Dict[str, Any]] = []
    token: Optional[str] = None
    engines_seen: Set[str] = set()

    try:
        while True:
            kwargs: Dict[str, Any] = {}
            if token:
                kwargs["NextToken"] = token
            resp = polly.describe_voices(**kwargs)
            for v in resp.get("Voices") or []:
                vid = v.get("Id")
                if not vid:
                    continue
                vid_str = str(vid).strip()
                if not vid_str:
                    continue
                lc = (v.get("LanguageCode") or "").strip()
                lang_name = (v.get("LanguageName") or "").strip()
                gender = (v.get("Gender") or "").strip()
                display = (v.get("Name") or vid_str).strip() or vid_str
                suffix_parts = [p for p in (lc, gender) if p]
                name = f"{display} ({', '.join(suffix_parts)})" if suffix_parts else display
                sup = v.get("SupportedEngines") or []
                eng_list = [str(e).strip().lower() for e in sup if e]
                for e in eng_list:
                    engines_seen.add(e)
                if not eng_list:
                    eng_list = ["standard", "neural"]
                raw_voices.append(
                    {
                        "id": vid_str,
                        "name": name,
                        "language_code": lc,
                        "language_name": lang_name or None,
                        "gender": gender.lower() if gender else None,
                        "supported_engines": eng_list,
                    }
                )
            token = resp.get("NextToken")
            if not token:
                break
    except ClientError as e:
        err = e.response.get("Error") or {}
        code = err.get("Code", "")
        logger.warning("Polly DescribeVoices failed: %s %s", code, err.get("Message", ""))
        if code in (
            "InvalidClientTokenId",
            "SignatureDoesNotMatch",
            "UnrecognizedClientException",
            "AuthFailure",
        ):
            raise AudioProviderError(
                "Credenciais AWS inválidas ou sem permissão para Polly.",
                provider="aws_polly",
                status_code=401,
            ) from e
        raise AudioProviderError(
            f"AWS Polly: {err.get('Message', str(e))}",
            provider="aws_polly",
        ) from e
    except BotoCoreError as e:
        logger.exception("Polly DescribeVoices BotoCoreError")
        raise AudioProviderError(f"AWS Polly: {e}", provider="aws_polly") from e

    raw_voices.sort(key=lambda x: ((x.get("language_code") or "").lower(), (x.get("id") or "").lower()))

    pref_order = ("generative", "neural", "long-form", "standard")
    engines_sorted = sorted(engines_seen, key=lambda e: (pref_order.index(e) if e in pref_order else 99, e))
    engines_out = [
        {"id": e, "name": _ENGINE_LABELS.get(e, e.replace("-", " ").title())} for e in engines_sorted
    ]

    return {"voices": raw_voices, "engines": engines_out, "total": len(raw_voices)}
