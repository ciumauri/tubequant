"""
Exceções de domínio para a API.
Use cases lançam essas exceções; o exception handler global traduz para HTTP.
Não use HTTPException dentro de use cases ou domain services.
"""


class DomainException(Exception):
    """Base para todas as exceções de domínio."""

    def __init__(self, message: str = "", code: str | None = None):
        self.message = message
        self.code = code or self.__class__.__name__
        super().__init__(message)


# --- Not Found (404) ---


class ResourceNotFoundError(DomainException):
    """Recurso não encontrado (ex.: plano, canal, nicho)."""


class PlanNotFoundError(ResourceNotFoundError):
    """Plano de conteúdo não encontrado ou não pertence ao usuário."""


class ChannelNotFoundError(ResourceNotFoundError):
    """Canal não encontrado ou não rastreado pelo usuário."""


class NicheNotFoundError(ResourceNotFoundError):
    """Nicho ou subnicho não encontrado."""


# --- Forbidden / Access (403) ---


class AccessDeniedError(DomainException):
    """Acesso negado ao recurso (ex.: plano de outro usuário)."""


# --- Bad Request / Validation (400) ---


class ValidationError(DomainException):
    """Validação de regra de negócio falhou (ex.: parâmetros inválidos)."""


class NotEligibleError(DomainException):
    """Usuário ou recurso não elegível para a operação."""


# --- Gateway / infraestrutura externa (503) ---


class ServiceUnavailableError(DomainException):
    """Gateway de pagamento ou serviço externo temporariamente indisponível."""
