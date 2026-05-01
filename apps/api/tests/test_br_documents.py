"""Validação CPF/CNPJ e nome para PIX Mercado Pago."""

import pytest

from app.utils.br_documents import is_valid_cpf, is_valid_cnpj, parse_cpf_or_cnpj, split_payer_name


def test_valid_cpf_known():
    assert is_valid_cpf("52998224725") is True


def test_invalid_cpf_checksum():
    assert is_valid_cpf("52998224726") is False


def test_parse_cpf_masked():
    kind, d = parse_cpf_or_cnpj("529.982.247-25")
    assert kind == "CPF"
    assert d == "52998224725"


def test_split_name_two_words():
    assert split_payer_name("Maria Silva") == ("Maria", "Silva")


def test_split_name_multiple():
    assert split_payer_name("João da Silva Sauro") == ("João", "da Silva Sauro")


def test_split_name_single_raises():
    with pytest.raises(ValueError, match="sobrenome"):
        split_payer_name("Madonna")


def test_valid_cnpj_known():
    # CNPJ gerado válido (ferramenta comum de teste)
    assert is_valid_cnpj("11222333000181") is True


def test_parse_cnpj():
    kind, d = parse_cpf_or_cnpj("11.222.333/0001-81")
    assert kind == "CNPJ"
    assert d == "11222333000181"
