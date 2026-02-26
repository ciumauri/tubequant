"""Parser para view_count_text do YouTube (ex: '1,2 mi de visualizações', '100K views')."""

import re


def parse_view_count_text(text: str | None) -> int | None:
    """
    Converte view_count_text para número inteiro.
    Exemplos: '1,2 mi de visualizações' -> 1_200_000, '100K views' -> 100_000.
    Retorna None se não conseguir parsear.
    """
    if not text or not isinstance(text, str):
        return None
    s = text.strip().lower()
    if not s:
        return None

    # Remove sufixos comuns (de visualizações, views, etc.)
    s = re.sub(r'\s*(de\s+)?(visualizações|views?|visualizações)\s*$', '', s, flags=re.I)
    s = s.strip().replace(',', '.').replace(' ', '')

    # Padrões: 1.2M, 1,2mi, 100k, 1.5b
    m = re.search(r'([\d.]+)\s*([kmb]i?|milhões?|mil|milhões?|m|k|b)\b', s, re.I)
    if m:
        num = float(m.group(1))
        unit = (m.group(2) or '').lower()
        if unit in ('k', 'mil'):
            return int(num * 1_000)
        if unit in ('m', 'mi', 'mi.', 'milhão', 'milhões', 'milhao', 'milhoes'):
            return int(num * 1_000_000)
        if unit in ('b', 'bi', 'bilhão', 'bilhões', 'bilhao', 'bilhoes'):
            return int(num * 1_000_000_000)
        return None

    # Apenas número (ex: 12345)
    m = re.search(r'^([\d.,]+)', s)
    if m:
        try:
            return int(float(m.group(1).replace(',', '.')))
        except (ValueError, TypeError):
            pass
    return None
