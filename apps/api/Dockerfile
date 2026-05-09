FROM python:3.11-slim

WORKDIR /app

# UID/GID do utilizador no host (make dev exporta HOST_UID/HOST_GID) — ficheiros em bind mounts não ficam com dono root.
ARG APP_UID=1000
ARG APP_GID=1000

# Dependências do sistema: build, Postgres, ffmpeg (narração em chunks), Playwright, Whisper, Tubequant Determinístico
RUN apt-get update && apt-get install -y \
    gcc \
    libpq-dev \
    curl \
    wget \
    gnupg \
    espeak-ng \
    ffmpeg \
    pkg-config \
    libavformat-dev \
    libavcodec-dev \
    libavdevice-dev \
    libavutil-dev \
    libswscale-dev \
    libswresample-dev \
    python3-dev \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Whisper/torch primeiro (wheel grande); depois o resto — menos falhas por timeout/rede/OOM no mesmo passo.
COPY requirements-whisper.txt requirements.txt ./
ENV PIP_DEFAULT_TIMEOUT=300
# Browsers FORA de /app: em dev o bind mount ./apps/api:/app escondia /app/.cache/ms-playwright da imagem.
ENV PLAYWRIGHT_BROWSERS_PATH=/opt/ms-playwright
RUN mkdir -p /opt/ms-playwright \
    && pip install --upgrade pip setuptools wheel \
    && pip install --no-cache-dir --retries 10 --prefer-binary -r requirements-whisper.txt \
    && pip install --no-cache-dir --retries 10 --prefer-binary -r requirements.txt \
    && python -m playwright install --with-deps chromium

# NLTK punkt (sentence splitting) — evita download em runtime
# spaCy en_core_web_sm: exigido por Misaki/Kokoro para inglês (lang_code=a, b)
RUN python -c "import nltk; nltk.download('punkt', quiet=True); nltk.download('punkt_tab', quiet=True)" \
    && python -m spacy download en_core_web_sm

# Baixar modelo Whisper base (cache para primeira execução)
RUN python -c "import whisper; whisper.load_model('base')" || echo "Whisper será baixado no primeiro uso"

RUN groupadd --gid ${APP_GID} tubequant \
    && useradd --uid ${APP_UID} --gid ${APP_GID} --no-log-init --home-dir /app --shell /usr/sbin/nologin tubequant

# Cliente Docker (sem daemon): `PICOCLAW_DOCKER_CONTAINER` → `docker exec` no container PicoClaw (ver docker-compose.picoclaw.yml).
COPY --from=docker:27-cli /usr/local/bin/docker /usr/local/bin/docker
RUN chmod 755 /usr/local/bin/docker

COPY . .
RUN chmod +x scripts/meta_ai_worker_entrypoint.sh
RUN chown -R tubequant:tubequant /app /opt/ms-playwright

USER tubequant
ENV HOME=/app

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
