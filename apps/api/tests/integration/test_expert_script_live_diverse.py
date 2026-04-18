"""
Geração real do pipeline Expert (vários nichos) usando BYOK já salvo no Postgres.

Rodar a partir de `apps/api` (o conftest carrega `.env` quando `LIVE_EXPERT_SCRIPT_TEST=1`):

  export LIVE_EXPERT_SCRIPT_TEST=1
  pytest tests/integration/test_expert_script_live_diverse.py -v -s --tb=short

Opcional: `export TEST_DATABASE_URL=postgresql://...` força o DSN (sobrepõe o do `.env`).
Opcional: `LIVE_LLM_TEST_USER_EMAIL` ou `LIVE_LLM_TEST_USER_ID` para forçar a conta.
Sem email no env, tenta `teste@tubequant.com` antes do fallback “user com mais configs”.

Se a LLM responder 401: a chave no banco não bate com o provedor, ou `ENCRYPTION_KEY`
do `.env` não é a mesma que cifrou `user_llm_configs.api_key`.

Contaminação (tema errado / clichês de outro domínio):
- Não existe prova de 100% só com regex; o teste abaixo usa **listas negativas por cenário**
  (contrato do teste: “este nicho não devia falar disto”).
- Para produção: segunda passagem LLM juiz, embeddings vs corpus “proibido”, ou revisão humana.
"""

from __future__ import annotations

import os
import re
from typing import Iterable

import pytest

pytestmark = [pytest.mark.integration, pytest.mark.slow, pytest.mark.live_llm]

LIVE = os.environ.get("LIVE_EXPERT_SCRIPT_TEST", "").strip().lower() in ("1", "true", "yes")


def _assert_sem_padroes_proibidos(texto: str, proibidos: Iterable[str], *, niche: str) -> None:
    """Falha o teste se algum substring (case-insensitive) aparecer no roteiro."""
    blob = (texto or "").lower()
    hits = [p.strip() for p in proibidos if p.strip() and p.strip().lower() in blob]
    assert not hits, f"Possível contaminação fora do nicho ({niche}): encontrado {hits!r}"


def _assert_en_nao_parece_pt_demais(script: str) -> None:
    """Heurística fraca: bloco EN não deve ser maioritariamente PT de abertura genérica."""
    sample = (script or "")[:4000].lower()
    # Marcadores em PT mesmo em roteiro EN — retirar blocos de marcador para não contar ruído
    sample = re.sub(r"\[[^\]]+\]", " ", sample)
    pt_markers = ("você ", "você.", "não ", "também ", "porque ", "hoje ", "vídeo ", "olá")
    score = sum(sample.count(m) for m in pt_markers)
    assert score < 40, f"Texto marcado como EN mas com muitos marcadores PT (score={score})"


def _markers_ok(script: str) -> bool:
    u = (script or "").upper()
    return (
        "[GANCHO]" in u
        and "[DESENVOLVIMENTO]" in u
        and ("[CONTEÚDO PRINCIPAL]" in u or "[CONTEUDO PRINCIPAL]" in u)
        and "[FECHAMENTO]" in u
    )


def _user_id_with_active_byok(db_session) -> str:
    if "sqlite" in (os.environ.get("DATABASE_URL") or "").lower():
        pytest.skip(
            "Banco é SQLite (testes padrão). Exporte TEST_DATABASE_URL com a mesma URL "
            "Postgres da app para ler user_llm_configs com chaves BYOK."
        )

    uid_override = (os.environ.get("LIVE_LLM_TEST_USER_ID") or "").strip()
    if uid_override:
        return uid_override

    from app.models.user import User

    emails: list[str] = []
    env_mail = (os.environ.get("LIVE_LLM_TEST_USER_EMAIL") or "").strip()
    if env_mail:
        emails.append(env_mail)
    for fixed in ("teste@tubequant.com",):
        if fixed not in emails:
            emails.append(fixed)
    for email in emails:
        u = db_session.query(User).filter(User.email == email).first()
        if u is not None:
            return str(u.id)

    from sqlalchemy import func

    from app.models.llm_config import UserLLMConfig

    # Conta com mais configs ativas (evita apanhar outro user com só 1 chave na BD partilhada).
    best = (
        db_session.query(UserLLMConfig.user_id, func.count(UserLLMConfig.id).label("n"))
        .filter(UserLLMConfig.is_active == True)
        .group_by(UserLLMConfig.user_id)
        .order_by(func.count(UserLLMConfig.id).desc())
        .first()
    )
    if best is None:
        pytest.skip("Nenhuma linha ativa em user_llm_configs neste banco.")
    return str(best[0])


@pytest.mark.skipif(not LIVE, reason="Defina LIVE_EXPERT_SCRIPT_TEST=1")
@pytest.mark.parametrize(
    "niche,subniche,topic,language,contaminacao_proibida",
    [
        (
            "Culinária",
            "Airfryer",
            "Erros comuns que deixam a comida seca",
            "pt-br",
            (
                "cockpit",
                "pista de pouso",
                "hangar",
                " jornada ",
                "no vídeo de hoje",
                "selic",
            ),
        ),
        (
            "Software",
            "APIs REST",
            "Why your first API design will fail at scale",
            "en",
            (
                "airfryer",
                "receita de bolo",
                "selic",
                "cockpit",
                " jornada ",
            ),
        ),
        (
            "Games",
            "Roguelikes",
            "Por que morrer rápido ensina mais que farmar safe",
            "pt-br",
            (
                "selic",
                "cdb",
                "airfryer",
                "cockpit",
                " jornada ",
            ),
        ),
    ],
)
def test_live_expert_script_diverse_with_db_byok(
    db_session, niche, subniche, topic, language, contaminacao_proibida
):
    from app.api.llm import generate_script_impl

    user_id = _user_id_with_active_byok(db_session)

    result = generate_script_impl(
        db=db_session,
        user_id=user_id,
        niche=niche,
        subniche=subniche,
        topic=topic,
        duration_minutes=10,
        style="educational",
        language=language,
        max_words=2100,
    )

    script = (result.get("script") or "").strip()
    narr = (result.get("narration_ready_text") or "").strip()

    assert result.get("metadata", {}).get("script_pipeline") == "expert"
    assert _markers_ok(script), f"marcadores ausentes ou script vazio (niche={niche})"
    assert len(narr) > 800, f"narracao muito curta ({len(narr)} chars) niche={niche}"

    wc = int(result.get("metadata", {}).get("word_count") or len(narr.split()))
    assert wc >= 500, f"poucas palavras ({wc}) — possível falha parcial da LLM niche={niche}"

    expert = result.get("metadata", {}).get("expert") or {}
    assert expert.get("outlier"), "expert.outlier vazio"
    assert expert.get("sections"), "expert.sections vazio"

    _assert_sem_padroes_proibidos(narr, contaminacao_proibida, niche=niche)
    if (language or "").lower().startswith("en"):
        _assert_en_nao_parece_pt_demais(script)
