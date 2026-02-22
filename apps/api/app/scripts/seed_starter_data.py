"""Script para popular dados iniciais do Starter AI.

Importa em INGLÊS por padrão (banco). Front exibe na língua escolhida quando i18n estiver implementado.
Nichos = categorias (Health, Wealth, Psychology, Technology, Travel, Entertainment, Relationships).
Subnichos = itens com RPM e canais; dados em app/data (importação única para o banco).
"""
import json
import sys
from pathlib import Path

# Add app directory to Python path
sys.path.insert(0, '/app')

from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy import create_engine
from app.core.database import get_db, Base
from app.models.niche import Niche, Subniche, NicheScore, SubnicheScore, VideoFormat
from app.repositories.niche_repository import NicheRepository, SubnicheRepository, NicheScoreRepository, SubnicheScoreRepository, VideoFormatRepository
from app.starter.domain.services.scoring_service import ScoringEngine  # noqa: F401 (pode ser usado em extensões do seed)

# Única fonte: app/data (dados do curso em inglês)
APP_DATA = Path(__file__).resolve().parent.parent / "data"
RPM_PATH = APP_DATA / "niche_rpm_benchmark.json"
CHANNELS_PATH = APP_DATA / "niche_example_channels.json"

# Nichos legados a remover para ficar só os do curso (inglês)
OLD_NICHE_NAMES = [
    "Tecnologia", "Finanças", "Saúde e Bem-Estar", "Educação",
    "Entretenimento", "Culinária", "Viagens", "Moda e Beleza",
]


def _load_rpm_rows():
    """Carrega lista de {category, niche, example_channel, rpm_usd}."""
    if not RPM_PATH.exists():
        return []
    try:
        return json.loads(RPM_PATH.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"⚠️  Could not load RPM file: {e}", file=sys.stderr)
        return []


def _load_channels_by_niche():
    """Retorna dict niche_name_lower -> list of channel URLs."""
    out = {}
    if not CHANNELS_PATH.exists():
        return out
    try:
        data = json.loads(CHANNELS_PATH.read_text(encoding="utf-8"))
        for row in data:
            name = (row.get("niche") or "").strip()
            if name:
                urls = row.get("example_channels") or []
                if isinstance(urls, str):
                    urls = [urls]
                out[name.lower()] = [u for u in urls if u]
    except Exception as e:
        print(f"⚠️  Could not load channels file: {e}", file=sys.stderr)
    return out


def seed_niches_and_subniches(db: Session):
    """Popula nichos (categorias) e subnichos em INGLÊS com RPM e canais. Remove nichos legados."""
    niche_repo = NicheRepository(db)
    subniche_repo = SubnicheRepository(db)

    # Remove nichos legados (português) para ficar só os do curso (inglês)
    for old_name in OLD_NICHE_NAMES:
        existing = niche_repo.get_by_name(old_name)
        if existing:
            niche_repo.delete(existing)
            print(f"🗑️  Removed old niche: {old_name}")

    rpm_rows = _load_rpm_rows()
    channels_by_niche = _load_channels_by_niche()

    if not rpm_rows:
        print("⚠️  No niche_rpm_benchmark.json in app/data; skipping niche/subniche seed.")
        return

    # Nichos = categorias únicas em inglês (Health, Wealth, Psychology, ...)
    categories = list({r.get("category") for r in rpm_rows if r.get("category")})
    categories.sort()
    created_niches = {}

    for category in categories:
        existing = niche_repo.get_by_name(category)
        if not existing:
            niche = Niche(
                name=category,
                category=category,
                description=f"Content about {category}",
            )
            created_niche = niche_repo.create(niche)
            created_niches[category] = created_niche
            print(f"✅ Created niche: {category}")
        else:
            created_niches[category] = existing
            print(f"⚠️  Niche already exists: {category}")

    # Subnichos = cada linha do RPM com rpm_benchmark e example_channels
    for row in rpm_rows:
        category = row.get("category")
        sub_name = (row.get("niche") or "").strip()
        if not category or not sub_name or category not in created_niches:
            continue
        niche = created_niches[category]
        rpm = float(row.get("rpm_usd", 0)) if row.get("rpm_usd") is not None else None
        channel_from_rpm = (row.get("example_channel") or "").strip()
        urls = list(channels_by_niche.get(sub_name.lower(), []))
        if channel_from_rpm and channel_from_rpm not in urls:
            urls.insert(0, channel_from_rpm)
        if not urls and channel_from_rpm:
            urls = [channel_from_rpm]
        example_channels_json = json.dumps([{"url": u, "name": u} for u in urls]) if urls else None

        existing = subniche_repo.get_by_name_and_niche(sub_name, niche.id)
        if not existing:
            subniche = Subniche(
                niche_id=niche.id,
                name=sub_name,
                description=None,
                rpm_benchmark=rpm,
                example_channels=example_channels_json,
            )
            subniche_repo.create(subniche)
            print(f"  ✅ Created subniche: {sub_name} (under {category}, RPM={rpm})")
        else:
            existing.rpm_benchmark = rpm
            existing.example_channels = example_channels_json
            db.commit()
            db.refresh(existing)
            print(f"  ⚠️  Updated subniche: {sub_name} (under {category})")


def seed_scores(db: Session):
    """Gera scores iniciais para nichos e subnichos."""
    niche_score_repo = NicheScoreRepository(db)
    subniche_score_repo = SubnicheScoreRepository(db)
    niche_repo = NicheRepository(db)
    subniche_repo = SubnicheRepository(db)
    
    # Obter todos os nichos e subnichos
    niches = niche_repo.get_all()
    subniches = []
    for niche in niches:
        subniches.extend(subniche_repo.get_by_niche_id(niche.id))
    
    # Gerar scores para nichos
    for niche in niches:
        existing = niche_score_repo.get_latest_by_niche_id(niche.id)
        if not existing:
            # Score simulado baseado no nome do nicho
            import random
            
            score = NicheScore(
                niche_id=niche.id,
                score=random.uniform(40, 90),
                competition_score=random.uniform(20, 80),
                growth_score=random.uniform(30, 85),
                monetization_score=random.uniform(25, 95),
                outlier_rate=random.uniform(5, 25),
                avg_vph=random.uniform(1000, 10000)
            )
            niche_score_repo.create(score)
            print(f"✅ Created score for niche: {niche.name} ({score.score:.1f})")
        else:
            print(f"⚠️  Score already exists for niche: {niche.name}")
    
    # Gerar scores para subnichos
    for subniche in subniches:
        existing = subniche_score_repo.get_latest_by_subniche_id(subniche.id)
        if not existing:
            import random
            
            score = SubnicheScore(
                subniche_id=subniche.id,
                score=random.uniform(35, 95),
                competition_score=random.uniform(15, 75),
                growth_score=random.uniform(25, 90),
                monetization_score=random.uniform(20, 90),
                outlier_rate=random.uniform(3, 30),
                avg_vph=random.uniform(800, 12000)
            )
            subniche_score_repo.create(score)
            print(f"  ✅ Created score for subniche: {subniche.name} ({score.score:.1f})")
        else:
            print(f"  ⚠️  Score already exists for subniche: {subniche.name}")


def seed_video_formats(db: Session):
    """Cria formatos de vídeo exemplo. Cada nicho recebe um conjunto diferente para variar no Starter."""
    format_repo = VideoFormatRepository(db)
    niche_repo = NicheRepository(db)

    def _prepare(data):
        d = data.copy()
        if "structure_json" in d and isinstance(d["structure_json"], dict):
            d["structure_json"] = str(d["structure_json"]).replace("'", '"')
        return d

    # Conjunto 1: educação / tutoriais
    formats_set_1 = [
        {"name": "Tutorial Rápido", "hook_template": "Aprenda {tópico} em {tempo} minutos!", "structure_json": {"intro": 10, "main": 300, "outro": 20}, "recommended_duration_seconds": 330, "cta_template": "Curtiu? Deixe seu like!"},
        {"name": "Análise Completa", "hook_template": "Tudo sobre {tópico} que ninguém te conta!", "structure_json": {"intro": 15, "development": 600, "conclusion": 45}, "recommended_duration_seconds": 660, "cta_template": "Compartilhe nos comentários!"},
        {"name": "Lista Top 5", "hook_template": "Top 5 {tópico} que vão mudar sua visão!", "structure_json": {"intro": 10, "items": 450, "outro": 20}, "recommended_duration_seconds": 480, "cta_template": "Qual seu favorito?"},
    ]
    # Conjunto 2: tech / reviews
    formats_set_2 = [
        {"name": "Shorts Viral", "hook_template": "Isso vai explodir em 60 segundos!", "structure_json": {"hook": 3, "core": 45, "cta": 5}, "recommended_duration_seconds": 60, "cta_template": "Salva e compartilha!"},
        {"name": "Review em 3 min", "hook_template": "Review honesto de {tópico} em 3 minutos.", "structure_json": {"intro": 15, "pros_cons": 120, "veredito": 30}, "recommended_duration_seconds": 180, "cta_template": "Comenta o que você acha!"},
        {"name": "Unboxing + Primeiros Passos", "hook_template": "Abri {tópico} e já testei tudo!", "structure_json": {"unbox": 60, "setup": 120, "dica": 30}, "recommended_duration_seconds": 210, "cta_template": "Se inscreve para mais!"},
    ]
    # Conjunto 3: finanças / negócios
    formats_set_3 = [
        {"name": "Análise de Mercado", "hook_template": "O que está acontecendo com {tópico}?", "structure_json": {"contexto": 60, "dados": 240, "previsão": 60}, "recommended_duration_seconds": 360, "cta_template": "Ativa o sininho!"},
        {"name": "Dica do Dia", "hook_template": "Uma dica de {tópico} que você pode usar hoje.", "structure_json": {"gancho": 10, "dica": 120, "ação": 20}, "recommended_duration_seconds": 150, "cta_template": "Salva para não perder!"},
        {"name": "Entrevista Rápida", "hook_template": "Perguntei a um especialista sobre {tópico}.", "structure_json": {"intro": 20, "perguntas": 400, "fechamento": 30}, "recommended_duration_seconds": 450, "cta_template": "Deixa sua dúvida nos comentários!"},
    ]
    all_sets = [formats_set_1, formats_set_2, formats_set_3]

    niches = niche_repo.get_all()
    for i, niche in enumerate(niches[:9]):  # até 9 nichos com formatos
        formatter_set = all_sets[i % len(all_sets)]
        for format_data in formatter_set:
            existing_formats = format_repo.get_by_niche_id(niche.id)
            if not any(f.name == format_data["name"] for f in existing_formats):
                data = _prepare(format_data)
                data["niche_id"] = niche.id
                data["subniche_id"] = None
                video_format = VideoFormat(**data)
                format_repo.create(video_format)
                print(f"✅ Created format '{format_data['name']}' for niche: {niche.name}")
            else:
                print(f"⚠️  Format '{format_data['name']}' already exists for niche: {niche.name}")


def main():
    """Função principal para executar o seed."""
    print("🌱 Starting Starter AI data seeding...")
    
    # Criar sessão direta do banco
    from app.core.config import settings
    engine = create_engine(settings.database_url)
    Session = sessionmaker(bind=engine)
    db = Session()
    
    try:
        print("\n📁 Seeding niches and subniches...")
        seed_niches_and_subniches(db)
        
        print("\n📊 Seeding scores...")
        seed_scores(db)
        
        print("\n🎬 Seeding video formats...")
        seed_video_formats(db)
        
        print("\n✅ Starter AI data seeding completed successfully!")
        print("\n🚀 You can now test endpoints:")
        print("   GET /api/starter/niches")
        print("   GET /api/starter/recommendations?goal=income")
        print("   POST /api/starter/content-plan")
        
    except Exception as e:
        print(f"\n❌ Error during seeding: {e}")
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
