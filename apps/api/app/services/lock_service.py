"""Lock service: Redis (preferred) or Postgres advisory lock for scraper concurrency."""
import hashlib
import logging
from abc import ABC, abstractmethod

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings

logger = logging.getLogger(__name__)


def _hash_key(key: str) -> int:
    """Stable integer hash for advisory lock (must fit in bigint)."""
    h = hashlib.sha256(key.encode()).hexdigest()
    return int(h[:15], 16) % (2**63)


class LockService(ABC):
    @abstractmethod
    def acquire(self, key: str, ttl_seconds: int) -> bool:
        """Acquire lock. Returns True if acquired, False if already held."""
        ...

    @abstractmethod
    def release(self, key: str) -> None:
        """Release lock."""
        ...


class RedisLockService(LockService):
    """Redis lock using SET key value NX EX seconds."""

    def __init__(self):
        self._client = None
        url = (settings.redis_url or "").strip()
        if url:
            try:
                import redis
                self._client = redis.from_url(url, decode_responses=True)
            except Exception as e:
                logger.warning("Redis lock service: client init failed: %s", e)

    def acquire(self, key: str, ttl_seconds: int) -> bool:
        if not self._client:
            return False
        try:
            # NX = set if not exists, EX = expiry in seconds
            return bool(self._client.set(key, "1", nx=True, ex=ttl_seconds))
        except Exception as e:
            logger.warning("Redis lock acquire failed: %s", e)
            return False

    def release(self, key: str) -> None:
        if not self._client:
            return
        try:
            self._client.delete(key)
        except Exception as e:
            logger.warning("Redis lock release failed: %s", e)


class PostgresAdvisoryLockService(LockService):
    """Postgres advisory lock via pg_try_advisory_lock(hashtext(key))."""

    def __init__(self, db: Session):
        self.db = db

    def acquire(self, key: str, ttl_seconds: int) -> bool:
        lock_id = _hash_key(key)
        row = self.db.execute(text("SELECT pg_try_advisory_lock(:id)"), {"id": lock_id}).scalar()
        return row is True

    def release(self, key: str) -> None:
        lock_id = _hash_key(key)
        self.db.execute(text("SELECT pg_advisory_unlock(:id)"), {"id": lock_id})
        self.db.commit()


def get_lock_service(db: Session | None = None) -> LockService:
    """Returns Redis lock if REDIS_URL and enable_redis; else Postgres advisory (requires db)."""
    use_redis = getattr(settings, "enable_redis", True) and (settings.redis_url or "").strip()
    if use_redis:
        redis_svc = RedisLockService()
        if redis_svc._client:
            return redis_svc
    if db is not None:
        return PostgresAdvisoryLockService(db)
    raise RuntimeError("Lock service: Redis not available and no DB session for advisory lock")
