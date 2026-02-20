"""Script para popular dados iniciais do Starter AI."""
import sys
import os

# Add app directory to Python path
sys.path.insert(0, '/app')

from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy import create_engine
from app.core.database import get_db, Base
from app.models.niche import Niche, Subniche, NicheScore, SubnicheScore, VideoFormat
from app.repositories.niche_repository import NicheRepository, SubnicheRepository, NicheScoreRepository, SubnicheScoreRepository, VideoFormatRepository
from app.starter.domain.services.scoring_service import ScoringEngine  # noqa: F401 (pode ser usado em extensões do seed)


def seed_niches_and_subniches(db: Session):
    """Popula nichos e subnichos iniciais."""
    niche_repo = NicheRepository(db)
    subniche_repo = SubnicheRepository(db)
    
    # Nichos principais
    nichos_data = [
        {"name": "Tecnologia", "category": "Technology", "description": "Conteúdo sobre tecnologia, gadgets e programação"},
        {"name": "Finanças", "category": "Finance", "description": "Educação financeira, investimentos e economia"},
        {"name": "Saúde e Bem-Estar", "category": "Health", "description": "Saúde, fitness, nutrição e bem-estar"},
        {"name": "Educação", "category": "Education", "description": "Cursos, tutoriais e aprendizado online"},
        {"name": "Entretenimento", "category": "Entertainment", "description": "Comédia, jogos e conteúdo de entretenimento"},
        {"name": "Culinária", "category": "Food", "description": "Receitas, técnicas de cozinha e gastronomia"},
        {"name": "Viagens", "category": "Travel", "description": "Destinos, dicas de viagem e turismo"},
        {"name": "Moda e Beleza", "category": "Fashion", "description": "Tendências, tutoriais de beleza e estilo"},
    ]
    
    # Subnichos por nicho
    subnichos_data = {
        "Tecnologia": [
            {"name": "Programação", "description": "Tutoriais de programação e desenvolvimento"},
            {"name": "Inteligência Artificial", "description": "IA, machine learning e automação"},
            {"name": "Gadgets e Reviews", "description": "Análises de produtos tecnológicos"},
            {"name": "Segurança Digital", "description": "Cibersegurança e privacidade online"},
        ],
        "Finanças": [
            {"name": "Investimentos para Iniciantes", "description": "Guia de investimentos básicos"},
            {"name": "Criptomoedas", "description": "Bitcoin, altcoins e blockchain"},
            {"name": "Educação Financeira", "description": "Planejamento financeiro pessoal"},
            {"name": "Renda Extra", "description": "Dicas para aumentar a renda"},
        ],
        "Saúde e Bem-Estar": [
            {"name": "Fitness em Casa", "description": "Treinos caseiros e sem equipamentos"},
            {"name": "Nutrição Saudável", "description": "Receitas saudáveis e dicas nutricionais"},
            {"name": "Meditação e Mindfulness", "description": "Técnicas de meditação e bem-estar mental"},
            {"name": "Yoga", "description": "Aulas e práticas de yoga"},
        ],
        "Educação": [
            {"name": "Idiomas", "description": "Aprender novos idiomas"},
            {"name": "Matemática", "description": "Aulas e explicações de matemática"},
            {"name": "História", "description": "Documentários e aulas de história"},
            {"name": "Ciências", "description": "Experimentos e explicações científicas"},
        ],
        "Entretenimento": [
            {"name": "Comédia Stand-up", "description": "Shows de comédia e piadas"},
            {"name": "Gameplays", "description": "Jogando e comentando jogos"},
            {"name": "Análise de Filmes", "description": "Críticas e resenhas de filmes"},
            {"name": "Memes e Virais", "description": "Conteúdo humorístico e viral"},
        ],
        "Culinária": [
            {"name": "Cozinha Rápida", "description": "Receitas rápidas e práticas"},
            {"name": "Confeitaria", "description": "Doces, bolos e sobremesas"},
            {"name": "Culinária Vegana", "description": "Receitas 100% vegetais"},
            {"name": "Culinária Internacional", "description": "Pratos de várias culturas"},
        ],
        "Viagens": [
            {"name": "Viagens Econômicas", "description": "Dicas para viajar barato"},
            {"name": "Backpacking", "description": "Aventuras e mochilão"},
            {"name": "Luxo e Resorts", "description": "Destinos de luxo e resorts"},
            {"name": "Viagens Nacionais", "description": "Conhecendo o próprio país"},
        ],
        "Moda e Beleza": [
            {"name": "Maquiagem", "description": "Tutoriais de maquiagem"},
            {"name": "Cuidados com a Pele", "description": "Skincare e tratamentos"},
            {"name": "Moda Sustentável", "description": "Moda consciente e eco-friendly"},
            {"name": "Hair Styling", "description": "Cortes, coloração e cuidados com cabelo"},
        ],
    }
    
    created_niches = {}
    
    # Criar nichos
    for niche_data in nichos_data:
        existing = niche_repo.get_by_name(niche_data["name"])
        if not existing:
            niche = Niche(**niche_data)
            created_niche = niche_repo.create(niche)
            created_niches[niche_data["name"]] = created_niche
            print(f"✅ Created niche: {niche_data['name']}")
        else:
            created_niches[niche_data["name"]] = existing
            print(f"⚠️  Niche already exists: {niche_data['name']}")
    
    # Criar subnichos
    for niche_name, subnichos_list in subnichos_data.items():
        niche = created_niches[niche_name]
        for subniche_data in subnichos_list:
            existing = subniche_repo.get_by_name_and_niche(subniche_data["name"], niche.id)
            if not existing:
                subniche_data["niche_id"] = niche.id
                subniche = Subniche(**subniche_data)
                created_subniche = subniche_repo.create(subniche)
                print(f"  ✅ Created subniche: {subniche_data['name']} (under {niche_name})")
            else:
                print(f"  ⚠️  Subniche already exists: {subniche_data['name']}")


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
    """Cria formatos de vídeo exemplo."""
    format_repo = VideoFormatRepository(db)
    subniche_repo = SubnicheRepository(db)
    niche_repo = NicheRepository(db)
    
    # Formatos base para todos os nichos
    base_formats = [
        {
            "name": "Tutorial Rápido",
            "hook_template": "Aprenda {tópico} em apenas {tempo} minutos!",
            "structure_json": {
                "intro": {"duration": 10, "content": "Gancho + apresentação"},
                "main": {"duration": 300, "content": "Conteúdo principal"},
                "outro": {"duration": 20, "content": "Resumo + CTA"}
            },
            "recommended_duration_seconds": 330,
            "cta_template": "Curtiu? Deixe seu like e se inscreva!"
        },
        {
            "name": "Análise Completa",
            "hook_template": "Descubra tudo sobre {tópico} que ninguém te conta!",
            "structure_json": {
                "intro": {"duration": 15, "content": "Problema + promessa"},
                "development": {"duration": 600, "content": "Análise detalhada"},
                "conclusion": {"duration": 45, "content": "Veredito + recomendações"}
            },
            "recommended_duration_seconds": 660,
            "cta_template": "Compartilhe sua opinião nos comentários!"
        },
        {
            "name": "Lista Top 5",
            "hook_template": "Top 5 {tópico} que vão mudar sua vida!",
            "structure_json": {
                "intro": {"duration": 10, "content": "Apresentação do tema"},
                "items": {"duration": 450, "content": "5 itens com detalhes"},
                "outro": {"duration": 20, "content": "Menção honrosa + CTA"}
            },
            "recommended_duration_seconds": 480,
            "cta_template": "Qual seu favorito? Comente abaixo!"
        }
    ]
    
    # Adicionar formatos para alguns nichos
    niches = niche_repo.get_all()[:3]  # Primeiros 3 nichos
    
    for niche in niches:
        for format_data in base_formats:
            existing_formats = format_repo.get_by_niche_id(niche.id)
            if not any(f.name == format_data["name"] for f in existing_formats):
                format_data["niche_id"] = niche.id
                format_data["structure_json"] = str(format_data["structure_json"]).replace("'", '"')
                video_format = VideoFormat(**format_data)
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
