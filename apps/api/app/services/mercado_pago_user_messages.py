"""Mensagens amigáveis para erros comuns da API Mercado Pago."""


def friendly_mercado_pago_error(message: str) -> str:
    if not message:
        return "Erro ao comunicar com o Mercado Pago."

    lower = message.lower()

    if "internal_error" in lower or lower.strip() == "internal_error":
        return (
            "O Mercado Pago devolveu erro interno (internal_error). Confira: modo teste vs produção "
            "do token e da conta; chave PIX na conta do recebedor; status em status.mercadopago.com. "
            "Se repetir, envie ao suporte MP o x-request-id que aparece nos logs da API."
        )

    if (
        "collector user without key" in lower
        or "without key enabled for qr" in lower
        or (
            "financial identity" in lower
            and ("collector" in lower or "without key" in lower or "qr" in lower)
        )
    ):
        return (
            "A conta Mercado Pago associada ao Access Token não tem chave PIX cadastrada "
            "e ativa. Cadastre uma chave PIX na mesma conta em que gerou as credenciais."
        )

    return message


def format_mercado_pago_api_error_body(data: dict, *, status_code: int, fallback_body: str) -> str:
    parts: list[str] = []
    m = data.get("message")
    if m:
        parts.append(str(m).strip())
    causes = data.get("cause")
    if isinstance(causes, list):
        for c in causes:
            if isinstance(c, dict):
                desc = c.get("description") or c.get("message")
                if desc:
                    s = str(desc).strip()
                    if s and s not in parts:
                        parts.append(s)
    if not parts:
        return (fallback_body or "").strip() or f"Erro Mercado Pago HTTP {status_code}"
    return ": ".join(parts)
