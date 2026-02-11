"""Testes do EarningsEstimator: estimativa de ganhos por views."""
from app.services.earnings_estimator import estimate_earnings, normalize_category


def test_normalize_category_default():
    """Testa normalização para categoria padrão."""
    assert normalize_category(None) == "default"
    assert normalize_category("") == "default"
    assert normalize_category("   ") == "default"
    assert normalize_category("qualquercoisa") == "default"


def test_normalize_category_financas():
    """Testa detecção de categoria finanças."""
    assert normalize_category("finanças") == "finanças"
    assert normalize_category("FINANÇAS") == "finanças"
    assert normalize_category("canal de finanças") == "finanças"


def test_normalize_category_tecnologia():
    """Testa detecção de categoria tecnologia."""
    assert normalize_category("tecnologia") == "tecnologia"
    # "tecnologia" contém "tecnologia", funciona
    assert normalize_category("canal de tecnologia") == "tecnologia"
    # "tech" não contém "tecnologia", retorna default
    assert normalize_category("tech") == "default"


def test_normalize_category_gaming():
    """Testa detecção de categoria gaming."""
    assert normalize_category("gaming") == "gaming"
    # "games" não contém "gaming" como substring, retorna default
    assert normalize_category("games") == "default"


def test_estimate_earnings_none():
    """Testa retorno None para view_count inválido."""
    assert estimate_earnings(None) is None
    assert estimate_earnings(0) is None
    assert estimate_earnings(-100) is None


def test_estimate_earnings_default_category():
    """Testa estimativa com categoria padrão."""
    result = estimate_earnings(120000)  # 120k views total
    assert result is not None
    min_usd, max_usd = result
    # 120k / 12 meses = 10k views/mês
    # CPM padrão: 1.0 - 4.0
    # Esperado: (10k / 1000) * 1.0 = 10 USD min, (10k / 1000) * 4.0 = 40 USD max
    assert min_usd == 10.0
    assert max_usd == 40.0


def test_estimate_earnings_with_monthly_views():
    """Testa estimativa usando monthly_views explícito."""
    result = estimate_earnings(120000, monthly_views=20000)
    assert result is not None
    min_usd, max_usd = result
    # 20k views/mês, CPM padrão: 1.0 - 4.0
    # Esperado: (20k / 1000) * 1.0 = 20 USD min, (20k / 1000) * 4.0 = 80 USD max
    assert min_usd == 20.0
    assert max_usd == 80.0


def test_estimate_earnings_financas_category():
    """Testa estimativa com categoria finanças (CPM mais alto)."""
    result = estimate_earnings(120000, category="finanças")
    assert result is not None
    min_usd, max_usd = result
    # 10k views/mês, CPM finanças: 3.0 - 8.0
    # Esperado: (10k / 1000) * 3.0 = 30 USD min, (10k / 1000) * 8.0 = 80 USD max
    assert min_usd == 30.0
    assert max_usd == 80.0


def test_estimate_earnings_gaming_category():
    """Testa estimativa com categoria gaming (CPM mais baixo)."""
    result = estimate_earnings(120000, category="gaming")
    assert result is not None
    min_usd, max_usd = result
    # 10k views/mês, CPM gaming: 1.0 - 3.0
    # Esperado: (10k / 1000) * 1.0 = 10 USD min, (10k / 1000) * 3.0 = 30 USD max
    assert min_usd == 10.0
    assert max_usd == 30.0


def test_estimate_earnings_monthly_views_zero():
    """Testa que monthly_views zero retorna None."""
    result = estimate_earnings(120000, monthly_views=0)
    assert result is None


def test_estimate_earnings_rounding():
    """Testa que valores são arredondados para 2 casas decimais."""
    result = estimate_earnings(33333)  # 33333 / 12 = 2777.75 views/mês
    assert result is not None
    min_usd, max_usd = result
    # Verifica que são floats com 2 casas decimais
    assert isinstance(min_usd, float)
    assert isinstance(max_usd, float)
    # Verifica arredondamento (não deve ter mais de 2 casas)
    assert len(str(min_usd).split('.')[-1]) <= 2
    assert len(str(max_usd).split('.')[-1]) <= 2
