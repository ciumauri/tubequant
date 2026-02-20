"""
Utilitários compartilhados para workers: lock de execução e logs estruturados.
Uso: adicione a raiz do repositório ao sys.path e importe:
  from workers.worker_utils import run_lock, log_structured
"""
import errno
import logging
import os
from contextlib import contextmanager
from typing import Any, Generator

logger = logging.getLogger(__name__)


def log_structured(worker_name: str, level: str, event: str, **kwargs: Any) -> None:
    """Log com campos fixos para parsing (worker, event, ...)."""
    parts = [f"worker={worker_name}", f"event={event}"]
    for k, v in kwargs.items():
        if v is not None:
            parts.append(f"{k}={v}")
    msg = " ".join(parts)
    getattr(logger, level)(msg)


@contextmanager
def run_lock(lock_path: str) -> Generator[bool, None, None]:
    """
    Lock de arquivo para evitar execuções duplicadas.
    Se não for possível obter o lock (outra instância rodando), yield False; senão yield True.
    Em ambientes sem fcntl (ex.: Windows), não aplica lock e yield True.
    """
    try:
        import fcntl
    except ImportError:
        yield True
        return
    fd = None
    try:
        fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o600)
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield True
    except BlockingIOError:
        yield False
    except OSError as e:
        if e.errno == errno.EAGAIN:
            yield False
        else:
            raise
    finally:
        if fd is not None:
            try:
                fcntl.flock(fd, fcntl.LOCK_UN)
                os.close(fd)
            except Exception:
                pass
