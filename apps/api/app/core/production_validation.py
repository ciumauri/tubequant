"""
Validação de variáveis críticas quando ENVIRONMENT indica produção.
Falha na subida (RuntimeError) para evitar deploy acidental inseguro.
"""

from __future__ import annotations

import logging

from app.core.config import settings

logger = logging.getLogger(__name__)

_DEFAULT_SECRET = "your-secret-key-change-in-production"


def is_production_environment() -> bool:
    env = (settings.environment or "").strip().lower()
    return env in ("production", "prod", "live")


def validate_production_settings() -> None:
    """
    Em produção, exige segredos fortes e CORS adequado.
    Defina ENVIRONMENT=development em CI/testes locais para não aplicar.
    """
    if not is_production_environment():
        return

    errors: list[str] = []

    if (settings.secret_key or "").strip() == _DEFAULT_SECRET:
        errors.append("SECRET_KEY não pode permanecer o valor padrão em produção")

    sk = (settings.secret_key or "").strip()
    if len(sk) < 32:
        errors.append("SECRET_KEY deve ter pelo menos 32 caracteres em produção")

    if not (settings.encryption_key or "").strip():
        errors.append("ENCRYPTION_KEY é obrigatória em produção (chaves BYOK dos utilizadores)")

    origins = settings.cors_origins_list
    only_loopback = True
    for o in origins:
        if not o:
            continue
        ol = o.lower()
        if "localhost" not in ol and "127.0.0.1" not in ol:
            only_loopback = False
            break
    if only_loopback and origins:
        errors.append(
            "CORS_ORIGINS / FRONTEND_ORIGIN devem incluir o domínio real do front em produção "
            "(não apenas localhost)"
        )

    db_url = (settings.database_url or "").lower()
    if "sqlite" in db_url:
        errors.append("DATABASE_URL não deve usar SQLite em produção; use PostgreSQL")

    if errors:
        msg = "Configuração insegura para produção: " + "; ".join(errors)
        logger.critical(msg)
        raise RuntimeError(msg)

    logger.info("Validação de produção: OK")
