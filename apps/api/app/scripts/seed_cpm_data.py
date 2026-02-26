"""
Script para popular dados iniciais de CPM por nicho e país.
Executar: PYTHONPATH=apps/api python apps/api/app/scripts/seed_cpm_data.py

Fonte de referência (2025): https://www.lenostube.com/en/youtube-cpm-rpm-rates/
"""
import sys
import os

# Adicionar path para importar app
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', '..'))

from app.core.database import SessionLocal
from app.repositories.cpm_repository import CPMRepository

# Nichos alinhados ao YOUTUBE_TOPIC_TO_NICHE do AdvancedEarningsEstimator
# (financas, tecnologia, esportes, jogos, entretenimento, educação, saúde, etc.)
SOURCE = "lenostube_2025"


def seed_cpm_data():
    """Popula banco com dados de CPM. Referência: LenosTube YouTube CPM & RPM Rates 2025."""
    db = SessionLocal()
    try:
        repo = CPMRepository(db)

        # CPM por nicho e país (USD por 1000 views). Ranges por nicho do artigo;
        # ajuste por país baseado em CPM por país (AU ~36, US ~33, BR ~1.14, IN ~0.83).
        # https://www.lenostube.com/en/youtube-cpm-rpm-rates/
        cpm_data = [
            # Finanças (Finance): $15–$50 avg (highest-paid niche 2025)
            {"niche": "financas", "country_code": "US", "cpm_min": 15.0, "cpm_max": 50.0, "source": SOURCE},
            {"niche": "financas", "country_code": "BR", "cpm_min": 2.0, "cpm_max": 8.0, "source": SOURCE},
            {"niche": "financas", "country_code": "UK", "cpm_min": 12.0, "cpm_max": 40.0, "source": SOURCE},
            {"niche": "financas", "country_code": "CA", "cpm_min": 14.0, "cpm_max": 45.0, "source": SOURCE},
            {"niche": "financas", "country_code": "AU", "cpm_min": 16.0, "cpm_max": 52.0, "source": SOURCE},
            {"niche": "financas", "country_code": "DE", "cpm_min": 10.0, "cpm_max": 35.0, "source": SOURCE},
            {"niche": "financas", "country_code": "IN", "cpm_min": 1.0, "cpm_max": 4.0, "source": SOURCE},
            # Tecnologia (Technology): $5–$30
            {"niche": "tecnologia", "country_code": "US", "cpm_min": 5.0, "cpm_max": 30.0, "source": SOURCE},
            {"niche": "tecnologia", "country_code": "BR", "cpm_min": 1.5, "cpm_max": 8.0, "source": SOURCE},
            {"niche": "tecnologia", "country_code": "UK", "cpm_min": 4.0, "cpm_max": 22.0, "source": SOURCE},
            {"niche": "tecnologia", "country_code": "DE", "cpm_min": 5.0, "cpm_max": 22.0, "source": SOURCE},
            {"niche": "tecnologia", "country_code": "JP", "cpm_min": 4.0, "cpm_max": 18.0, "source": SOURCE},
            {"niche": "tecnologia", "country_code": "AU", "cpm_min": 6.0, "cpm_max": 28.0, "source": SOURCE},
            {"niche": "tecnologia", "country_code": "IN", "cpm_min": 0.8, "cpm_max": 4.0, "source": SOURCE},
            # Esportes (Sports): premium CPM, marcas fortes
            {"niche": "esportes", "country_code": "US", "cpm_min": 8.0, "cpm_max": 35.0, "source": SOURCE},
            {"niche": "esportes", "country_code": "BR", "cpm_min": 2.0, "cpm_max": 10.0, "source": SOURCE},
            {"niche": "esportes", "country_code": "UK", "cpm_min": 7.0, "cpm_max": 28.0, "source": SOURCE},
            {"niche": "esportes", "country_code": "AU", "cpm_min": 9.0, "cpm_max": 38.0, "source": SOURCE},
            {"niche": "esportes", "country_code": "DE", "cpm_min": 6.0, "cpm_max": 25.0, "source": SOURCE},
            {"niche": "esportes", "country_code": "ES", "cpm_min": 5.0, "cpm_max": 20.0, "source": SOURCE},
            # Jogos (Gaming): $4–$15
            {"niche": "jogos", "country_code": "US", "cpm_min": 4.0, "cpm_max": 15.0, "source": SOURCE},
            {"niche": "jogos", "country_code": "BR", "cpm_min": 1.2, "cpm_max": 5.0, "source": SOURCE},
            {"niche": "jogos", "country_code": "UK", "cpm_min": 3.5, "cpm_max": 12.0, "source": SOURCE},
            {"niche": "jogos", "country_code": "KR", "cpm_min": 3.0, "cpm_max": 11.0, "source": SOURCE},
            {"niche": "jogos", "country_code": "JP", "cpm_min": 3.0, "cpm_max": 10.0, "source": SOURCE},
            {"niche": "jogos", "country_code": "DE", "cpm_min": 4.0, "cpm_max": 14.0, "source": SOURCE},
            # Educação (Education): $10–$25
            {"niche": "educação", "country_code": "US", "cpm_min": 10.0, "cpm_max": 25.0, "source": SOURCE},
            {"niche": "educação", "country_code": "BR", "cpm_min": 2.0, "cpm_max": 6.0, "source": SOURCE},
            {"niche": "educação", "country_code": "UK", "cpm_min": 8.0, "cpm_max": 20.0, "source": SOURCE},
            {"niche": "educação", "country_code": "IN", "cpm_min": 1.0, "cpm_max": 4.0, "source": SOURCE},
            {"niche": "educação", "country_code": "DE", "cpm_min": 7.0, "cpm_max": 18.0, "source": SOURCE},
            # Saúde (Health & Fitness): $7–$20
            {"niche": "saúde", "country_code": "US", "cpm_min": 7.0, "cpm_max": 20.0, "source": SOURCE},
            {"niche": "saúde", "country_code": "BR", "cpm_min": 2.0, "cpm_max": 6.0, "source": SOURCE},
            {"niche": "saúde", "country_code": "UK", "cpm_min": 6.0, "cpm_max": 16.0, "source": SOURCE},
            {"niche": "saúde", "country_code": "AU", "cpm_min": 8.0, "cpm_max": 22.0, "source": SOURCE},
            {"niche": "saúde", "country_code": "DE", "cpm_min": 6.0, "cpm_max": 17.0, "source": SOURCE},
            # Beleza/Moda (Beauty and Fashion): $5–$18
            {"niche": "beleza", "country_code": "US", "cpm_min": 5.0, "cpm_max": 18.0, "source": SOURCE},
            {"niche": "beleza", "country_code": "BR", "cpm_min": 1.5, "cpm_max": 6.0, "source": SOURCE},
            {"niche": "beleza", "country_code": "UK", "cpm_min": 4.0, "cpm_max": 14.0, "source": SOURCE},
            {"niche": "moda", "country_code": "US", "cpm_min": 5.0, "cpm_max": 18.0, "source": SOURCE},
            {"niche": "moda", "country_code": "BR", "cpm_min": 1.5, "cpm_max": 6.0, "source": SOURCE},
            # Viagem (Travel): $6–$20
            {"niche": "viagem", "country_code": "US", "cpm_min": 6.0, "cpm_max": 20.0, "source": SOURCE},
            {"niche": "viagem", "country_code": "BR", "cpm_min": 1.8, "cpm_max": 7.0, "source": SOURCE},
            {"niche": "viagem", "country_code": "UK", "cpm_min": 5.0, "cpm_max": 16.0, "source": SOURCE},
            {"niche": "viagem", "country_code": "AU", "cpm_min": 7.0, "cpm_max": 22.0, "source": SOURCE},
            # DIY/HowTo: $5–$12
            {"niche": "howto", "country_code": "US", "cpm_min": 5.0, "cpm_max": 12.0, "source": SOURCE},
            {"niche": "howto", "country_code": "BR", "cpm_min": 1.5, "cpm_max": 5.0, "source": SOURCE},
            {"niche": "howto", "country_code": "UK", "cpm_min": 4.0, "cpm_max": 10.0, "source": SOURCE},
            # Entretenimento (Entertainment): $2–$8
            {"niche": "entretenimento", "country_code": "US", "cpm_min": 2.0, "cpm_max": 8.0, "source": SOURCE},
            {"niche": "entretenimento", "country_code": "BR", "cpm_min": 0.8, "cpm_max": 3.5, "source": SOURCE},
            {"niche": "entretenimento", "country_code": "UK", "cpm_min": 2.0, "cpm_max": 7.0, "source": SOURCE},
            {"niche": "entretenimento", "country_code": "MX", "cpm_min": 1.0, "cpm_max": 4.0, "source": SOURCE},
            {"niche": "entretenimento", "country_code": "IN", "cpm_min": 0.5, "cpm_max": 2.5, "source": SOURCE},
            # Música (Music): ~$1.36 avg, low CPM
            {"niche": "música", "country_code": "US", "cpm_min": 1.0, "cpm_max": 3.5, "source": SOURCE},
            {"niche": "música", "country_code": "BR", "cpm_min": 0.5, "cpm_max": 2.0, "source": SOURCE},
            {"niche": "música", "country_code": "UK", "cpm_min": 0.9, "cpm_max": 3.0, "source": SOURCE},
            {"niche": "música", "country_code": "IN", "cpm_min": 0.3, "cpm_max": 1.2, "source": SOURCE},
            # Lifestyle / negócios (compatibilidade com seeds antigos)
            {"niche": "lifestyle", "country_code": "US", "cpm_min": 3.0, "cpm_max": 8.0, "source": SOURCE},
            {"niche": "lifestyle", "country_code": "BR", "cpm_min": 1.0, "cpm_max": 4.0, "source": SOURCE},
            {"niche": "lifestyle", "country_code": "UK", "cpm_min": 2.5, "cpm_max": 6.5, "source": SOURCE},
            {"niche": "negócios", "country_code": "US", "cpm_min": 10.0, "cpm_max": 40.0, "source": SOURCE},
            {"niche": "negócios", "country_code": "BR", "cpm_min": 2.0, "cpm_max": 9.0, "source": SOURCE},
            {"niche": "negócios", "country_code": "UK", "cpm_min": 8.0, "cpm_max": 32.0, "source": SOURCE},
            # Comédia
            {"niche": "comédia", "country_code": "US", "cpm_min": 2.0, "cpm_max": 7.0, "source": SOURCE},
            {"niche": "comédia", "country_code": "BR", "cpm_min": 0.8, "cpm_max": 3.5, "source": SOURCE},
            {"niche": "comédia", "country_code": "UK", "cpm_min": 1.8, "cpm_max": 6.0, "source": SOURCE},
            # Culinária (Food)
            {"niche": "culinária", "country_code": "US", "cpm_min": 3.0, "cpm_max": 10.0, "source": SOURCE},
            {"niche": "culinária", "country_code": "BR", "cpm_min": 1.0, "cpm_max": 4.0, "source": SOURCE},
            {"niche": "culinária", "country_code": "UK", "cpm_min": 2.5, "cpm_max": 8.0, "source": SOURCE},
            # Default (fallback; baseado em média global ~$3.50)
            {"niche": "default", "country_code": "US", "cpm_min": 2.5, "cpm_max": 6.0, "source": "fallback"},
            {"niche": "default", "country_code": "BR", "cpm_min": 0.8, "cpm_max": 2.5, "source": "fallback"},
            {"niche": "default", "country_code": "UK", "cpm_min": 2.0, "cpm_max": 5.0, "source": "fallback"},
            {"niche": "default", "country_code": "AU", "cpm_min": 3.0, "cpm_max": 7.0, "source": "fallback"},
            {"niche": "default", "country_code": "DE", "cpm_min": 2.0, "cpm_max": 5.5, "source": "fallback"},
            {"niche": "default", "country_code": "IN", "cpm_min": 0.5, "cpm_max": 1.5, "source": "fallback"},
        ]
        
        # Inserir dados de CPM
        configs = repo.bulk_create_cpm_configs(cpm_data)
        print(f"✅ Criadas/atualizadas {len(configs)} configurações de CPM")
        
        # Dados de países
        country_data = [
            {"country_code": "US", "country_name": "United States", "region": "North America", "economic_tier": "high", "avg_cpm_multiplier": 1.0},
            {"country_code": "BR", "country_name": "Brazil", "region": "Latin America", "economic_tier": "medium", "avg_cpm_multiplier": 0.3},
            {"country_code": "UK", "country_name": "United Kingdom", "region": "Europe", "economic_tier": "high", "avg_cpm_multiplier": 0.8},
            {"country_code": "CA", "country_name": "Canada", "region": "North America", "economic_tier": "high", "avg_cpm_multiplier": 0.7},
            {"country_code": "AU", "country_name": "Australia", "region": "Oceania", "economic_tier": "high", "avg_cpm_multiplier": 0.6},
            {"country_code": "DE", "country_name": "Germany", "region": "Europe", "economic_tier": "high", "avg_cpm_multiplier": 0.8},
            {"country_code": "FR", "country_name": "France", "region": "Europe", "economic_tier": "high", "avg_cpm_multiplier": 0.7},
            {"country_code": "IT", "country_name": "Italy", "region": "Europe", "economic_tier": "medium", "avg_cpm_multiplier": 0.6},
            {"country_code": "ES", "country_name": "Spain", "region": "Europe", "economic_tier": "medium", "avg_cpm_multiplier": 0.5},
            {"country_code": "MX", "country_name": "Mexico", "region": "Latin America", "economic_tier": "medium", "avg_cpm_multiplier": 0.4},
            {"country_code": "AR", "country_name": "Argentina", "region": "Latin America", "economic_tier": "medium", "avg_cpm_multiplier": 0.3},
            {"country_code": "CO", "country_name": "Colombia", "region": "Latin America", "economic_tier": "medium", "avg_cpm_multiplier": 0.3},
            {"country_code": "JP", "country_name": "Japan", "region": "Asia", "economic_tier": "high", "avg_cpm_multiplier": 0.7},
            {"country_code": "KR", "country_name": "South Korea", "region": "Asia", "economic_tier": "high", "avg_cpm_multiplier": 0.6},
            {"country_code": "CN", "country_name": "China", "region": "Asia", "economic_tier": "medium", "avg_cpm_multiplier": 0.4},
            {"country_code": "IN", "country_name": "India", "region": "Asia", "economic_tier": "low", "avg_cpm_multiplier": 0.2},
            {"country_code": "RU", "country_name": "Russia", "region": "Eastern Europe", "economic_tier": "medium", "avg_cpm_multiplier": 0.3},
            {"country_code": "ZA", "country_name": "South Africa", "region": "Africa", "economic_tier": "medium", "avg_cpm_multiplier": 0.3},
            {"country_code": "NG", "country_name": "Nigeria", "region": "Africa", "economic_tier": "low", "avg_cpm_multiplier": 0.2},
            {"country_code": "EG", "country_name": "Egypt", "region": "Africa", "economic_tier": "low", "avg_cpm_multiplier": 0.2},
        ]
        
        # Inserir dados de países
        for country in country_data:
            existing = repo.get_country_info(country["country_code"])
            if not existing:
                repo.create_country_info(**country)
        
        print(f"✅ Criadas/atualizadas informações de {len(country_data)} países")
        
        # Mostrar estatísticas
        stats = repo.get_cpm_stats_by_niche()
        print("\n📊 Estatísticas de CPM por nicho:")
        for niche, data in stats.items():
            print(f"  {niche}: ${data['cpm_min_global']:.2f}-${data['cpm_max_global']:.2f} (avg: ${data['cpm_avg_global']:.2f})")
        
        print("\n✅ Dados de CPM populados com sucesso!")
        
    except Exception as e:
        print(f"❌ Erro ao popular dados: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed_cpm_data()
