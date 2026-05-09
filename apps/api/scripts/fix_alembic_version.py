#!/usr/bin/env python3
"""
Ajustes pontuais em alembic_version antes de `alembic upgrade head` (ex.: Docker).

Revisões antigas removidas do repositório podem ficar gravadas no DB; aqui só
corrigimos casos conhecidos. A cadeia atual inclui 043_user_llm e 046 (046 é
idempotente se sort_order já existir).
"""
from __future__ import annotations

import os
import sys

# revision antiga no DB → revision equivalente no repositório atual
RENAMES: dict[str, str] = {
    # Migração 032_add_outlier_patterns_table foi removida; outlier_patterns fica em 043_outlier_patterns.
    # Se o DB só tinha esta revisão aplicada (tabela outlier_patterns já existe), avançar para a próxima
    # revisão linear que ainda existe no código.
    "032_add_outlier_patterns_table": "032_thumbnail_history",
    # OpenClaw removido do repo; head atual é 053_script_locale_widen.
    "054_openclaw_observations": "053_script_locale_widen",
}

# Após renomear estas revisões, remover tabela órfã (se existir).
_DROP_TABLE_AFTER_RENAME: dict[str, str] = {
    "054_openclaw_observations": "openclaw_observations",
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
                    tbl = _DROP_TABLE_AFTER_RENAME.get(old)
                    if tbl:
                        conn.execute(text(f'DROP TABLE IF EXISTS "{tbl}" CASCADE'))
                        print(
                            f"[fix_alembic_version] removida tabela órfã (se existia): {tbl!r}",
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
