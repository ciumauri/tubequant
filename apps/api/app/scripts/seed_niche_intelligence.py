"""
Popula rpm_benchmark, example_channels e optimization_rules na tabela niches
a partir dos JSONs em docs/data (niche_rpm_benchmark.json e niche_example_channels.json).
Associação por nome do nicho (case-insensitive).
"""
import json
import os
import sys
from pathlib import Path

# project root (parent of apps/api)
REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent
DOCS_DATA = REPO_ROOT / "docs" / "data"
RPM_PATH = DOCS_DATA / "niche_rpm_benchmark.json"
CHANNELS_PATH = DOCS_DATA / "niche_example_channels.json"


def _norm(s: str) -> str:
    return (s or "").strip().lower()


def load_rpm_by_niche() -> dict[str, float]:
    """niche_name_lower -> rpm_usd."""
    out = {}
    if not RPM_PATH.exists():
        return out
    try:
        data = json.loads(RPM_PATH.read_text(encoding="utf-8"))
        for row in data:
            name = row.get("niche") or row.get("niche_name")
            if name:
                out[_norm(name)] = float(row.get("rpm_usd", 0))
    except Exception as e:
        print(f"Warning: could not load RPM file: {e}", file=sys.stderr)
    return out


def load_channels_by_niche() -> dict[str, list[str]]:
    """niche_name_lower -> list of channel URLs."""
    out = {}
    if not CHANNELS_PATH.exists():
        return out
    try:
        data = json.loads(CHANNELS_PATH.read_text(encoding="utf-8"))
        for row in data:
            name = row.get("niche")
            if name:
                urls = row.get("example_channels") or []
                if isinstance(urls, str):
                    urls = [urls]
                out[_norm(name)] = [u for u in urls if u]
    except Exception as e:
        print(f"Warning: could not load channels file: {e}", file=sys.stderr)
    return out


def default_optimization_rules() -> dict:
    """Checklist genérico de otimização (título, tags, descrição, endscreens)."""
    return {
        "titulo": [
            "Incluir número ou lista quando fizer sentido",
            "Palavra-chave nos primeiros 60 caracteres",
            "3 referências de títulos que performam no nicho",
        ],
        "tags": ["Até 500 caracteres", "Palavras-chave principais", "Variações e sinônimos"],
        "descricao": ["Primeiras 2 linhas com CTA", "Palavras-chave no início", "Links e timestamps"],
        "endscreens": ["Elementos nos últimos 5–20 segundos", "Inscrição e vídeo sugerido"],
    }


def run_seed(db):
    from app.repositories.niche_repository import NicheRepository

    niche_repo = NicheRepository(db)
    rpm_by_niche = load_rpm_by_niche()
    channels_by_niche = load_channels_by_niche()
    default_rules = default_optimization_rules()
    updated = 0
    for niche in niche_repo.get_all():
        key = _norm(niche.name)
        rpm = rpm_by_niche.get(key)
        channels = channels_by_niche.get(key)
        rules = default_rules
        if rpm is not None or channels is not None:
            if rpm is not None:
                niche.rpm_benchmark = rpm
            if channels is not None:
                # Formato: [{"name": "...", "url": "..."}]; sem nome usamos a URL
                niche.example_channels = json.dumps(
                    [{"name": url, "url": url} for url in channels]
                )
            if not (niche.optimization_rules and niche.optimization_rules.strip()):
                niche.optimization_rules = json.dumps(rules)
            db.commit()
            db.refresh(niche)
            updated += 1
    return updated


def main():
    from app.core.database import SessionLocal
    from app.core.config import settings

    db_url = os.environ.get("DATABASE_URL") or getattr(settings, "database_url", None) or "sqlite:///./tubequant.db"
    if "sqlite" in db_url:
        from sqlalchemy import create_engine
        from app.core.database import Base
        engine = create_engine(db_url, connect_args={"check_same_thread": False})
        Base.metadata.create_all(engine)
        from sqlalchemy.orm import sessionmaker
        Session = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    else:
        Session = SessionLocal
    db = Session()
    try:
        n = run_seed(db)
        print(f"Updated {n} niches with rpm_benchmark/example_channels/optimization_rules.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
