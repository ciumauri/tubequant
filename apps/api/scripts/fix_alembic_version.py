#!/usr/bin/env python3
"""
Roda antes de `alembic upgrade head` no Docker.

A revisão 046_user_llm_config_sort_order foi unificada em 043_user_llm_config_sort_order.
Bases antigas ainda tinham version_num = 046 → Alembic falhava ao carregar o grafo.
"""
from __future__ import annotations

import os
import sys

# revision órfã no DB → revision atual no repositório
RENAMES: dict[str, str] = {
    "046_user_llm_config_sort_order": "043_user_llm_config_sort_order",
}


def main() -> int:
    url = (os.environ.get("DATABASE_URL") or "").strip()
    if not url:
        return 0
    try:
        from sqlalchemy import create_engine, text
    except ImportError:
        return 0
    try:
        engine = create_engine(url, pool_pre_ping=True)
        with engine.begin() as conn:
            for old, new in RENAMES.items():
                result = conn.execute(
                    text("UPDATE alembic_version SET version_num = :new WHERE version_num = :old"),
                    {"new": new, "old": old},
                )
                if result.rowcount:
                    print(
                        f"[fix_alembic_version] alembic_version atualizado: {old!r} -> {new!r}",
                        file=sys.stderr,
                    )
    except OSError as e:
        print(f"[fix_alembic_version] ignorado (DB indisponível): {e}", file=sys.stderr)
        return 0
    except Exception as e:
        print(f"[fix_alembic_version] erro: {e}", file=sys.stderr)
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
