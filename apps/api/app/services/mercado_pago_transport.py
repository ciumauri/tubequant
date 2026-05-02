"""Erros e timeouts HTTP ao contactar api.mercadopago.com."""

from __future__ import annotations

import httpx

# Ligações lentas (ex.: Docker, TLS) — connect separado do read.
# Handshake TLS pode exceder o default do httpx (5s) se rede/DNS estiver lentos.
_DEFAULT_READ_S = 45.0

# Tentativas em falhas de transporte (timeout TLS, DNS, reset) antes de desistir.
MP_TRANSPORT_ATTEMPTS = 3


def mercado_pago_http_timeout(*, read_s: float = _DEFAULT_READ_S) -> httpx.Timeout:
    connect = min(90.0, max(30.0, float(read_s)))
    return httpx.Timeout(connect=connect, read=float(read_s), write=float(read_s), pool=15.0)


def mercado_pago_transport_backoff_s(attempt_index: int) -> float:
    """Pausa entre tentativas de rede (ex.: 0.45s, 0.9s)."""
    return 0.45 * (2**attempt_index)


class MercadoPagoTransportError(Exception):
    """Falha de rede antes de uma resposta HTTP utilizável (timeout TLS, DNS, recusa, etc.)."""

    def __init__(self, message: str | None = None, *, cause: Exception | None = None):
        self.cause_exc: Exception | None = cause
        super().__init__(
            message
            or (
                "Não foi possível ligar ao Mercado Pago (rede lenta ou bloqueada). "
                "Verifique firewall, proxy e DNS do servidor; em Docker, confirme acesso a "
                "https://api.mercadopago.com a partir do contentor. Tente novamente."
            )
        )
