"""
Tipos compatíveis com SQLite (testes) e PostgreSQL (produção/Docker).
"""

import os
import uuid
from sqlalchemy import String
from sqlalchemy.types import TypeDecorator, CHAR
from sqlalchemy.dialects.postgresql import UUID as PG_UUID, ENUM as PG_ENUM


def _is_sqlite():
    url = os.environ.get("DATABASE_URL", "") or ""
    return "sqlite" in url.lower()


class CompatUUID(TypeDecorator):
    """UUID: CHAR(36) no SQLite, postgresql.UUID no PostgreSQL."""
    impl = CHAR(36)
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(PG_UUID(as_uuid=True))
        return dialect.type_descriptor(CHAR(36))

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if dialect.name == "postgresql":
            return value
        return str(value) if isinstance(value, uuid.UUID) else value

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        if isinstance(value, uuid.UUID):
            return value
        return uuid.UUID(value)


def role_enum_column(enum_class, pg_enum_name="userrole", default=None):
    """Coluna Enum: SA Enum no SQLite, PG ENUM no Postgres (create_type=False)."""
    from sqlalchemy import Column, Enum as SAEnum

    default = default or next(iter(enum_class))
    if _is_sqlite():
        return Column(SAEnum(enum_class), nullable=False, default=default)
    return Column(
        PG_ENUM(enum_class, name=pg_enum_name, create_type=False),
        nullable=False,
        default=default,
        server_default=default.value if hasattr(default, "value") else str(default),
    )
