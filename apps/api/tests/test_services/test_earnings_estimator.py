"""Testes do EarningsEstimator: estimativa de ganhos por views."""
from unittest.mock import patch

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


@patch('app.services.earnings_estimator.settings')
def test_estimate_earnings_default_category(mock_settings):
    """Testa estimativa com categoria padrão; CPM em BRL, convertido para USD (÷5)."""
    mock_settings.usd_brl_exchange_rate = 5.0
    result = estimate_earnings(120000)  # 120k/60 = 2k views/mês, CPM 1-4 BRL → (2, 8) BRL → (0.4, 1.6) USD
    assert result is not None
    min_usd, max_usd = result
    assert min_usd == 0.4
    assert max_usd == 1.6


@patch('app.services.earnings_estimator.settings')
def test_estimate_earnings_with_monthly_views(mock_settings):
    """Testa estimativa usando monthly_views; CPM em BRL, convertido para USD (÷5)."""
    mock_settings.usd_brl_exchange_rate = 5.0
    result = estimate_earnings(120000, monthly_views=20000)  # (20, 80) BRL → (4, 16) USD
    assert result is not None
    min_usd, max_usd = result
    assert min_usd == 4.0
    assert max_usd == 16.0


@patch('app.services.earnings_estimator.settings')
def test_estimate_earnings_financas_category(mock_settings):
    """Testa estimativa com categoria finanças; CPM em BRL, convertido para USD (÷5)."""
    mock_settings.usd_brl_exchange_rate = 5.0
    result = estimate_earnings(120000, category="finanças")  # (6, 16) BRL → (1.2, 3.2) USD
    assert result is not None
    min_usd, max_usd = result
    assert min_usd == 1.2
    assert max_usd == 3.2


@patch('app.services.earnings_estimator.settings')
def test_estimate_earnings_gaming_category(mock_settings):
    """Testa estimativa com categoria gaming; CPM em BRL, convertido para USD (÷5)."""
    mock_settings.usd_brl_exchange_rate = 5.0
    result = estimate_earnings(120000, category="gaming")  # (2, 6) BRL → (0.4, 1.2) USD
    assert result is not None
    min_usd, max_usd = result
    assert min_usd == 0.4
    assert max_usd == 1.2


def test_estimate_earnings_monthly_views_zero():
    """Testa que monthly_views zero retorna None."""
    result = estimate_earnings(120000, monthly_views=0)
    assert result is None


def test_estimate_earnings_rounding():
    """Testa que valores são arredondados para 2 casas decimais."""
    result = estimate_earnings(33333)  # 33333 / 60 = 555 views/mês
    assert result is not None
    min_usd, max_usd = result
    assert isinstance(min_usd, float)
    assert isinstance(max_usd, float)
    assert len(str(min_usd).split('.')[-1]) <= 2
    assert len(str(max_usd).split('.')[-1]) <= 2
