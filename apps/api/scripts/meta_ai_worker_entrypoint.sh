#!/bin/sh
# Arranque do meta_ai_worker: se correr como root (docker-compose), alinha dono de
# ``/app/meta_ai`` a HOST_UID/HOST_GID antes de largar privilégios. Corrige JSON/pasta
# criados como root no bind mount ``./apps/api:/app``, que causam PermissionError no Playwright.
set -eu

TARGET_UID="${HOST_UID:-1000}"
TARGET_GID="${HOST_GID:-1000}"

if [ "$(id -u)" -eq 0 ] && [ -d /app/meta_ai ]; then
  chown -R "${TARGET_UID}:${TARGET_GID}" /app/meta_ai 2>/dev/null || true
  chmod 755 /app/meta_ai 2>/dev/null || true
  # Ficheiros legíveis pelo mesmo uid/gid que a API (640 alinha com storage_state_init).
  find /app/meta_ai -maxdepth 4 -type f -name '*.json' -exec chmod 640 {} \; 2>/dev/null || true
fi

if [ "$(id -u)" -eq 0 ] && command -v setpriv >/dev/null 2>&1; then
  exec setpriv --reuid="${TARGET_UID}" --regid="${TARGET_GID}" --clear-groups -- "$@"
fi

exec "$@"
