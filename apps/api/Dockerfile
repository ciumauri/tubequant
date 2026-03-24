FROM python:3.11-slim

WORKDIR /app

# Dependências do sistema: build, Postgres, ffmpeg (narração em chunks), Playwright, Whisper, Tubequant Determinístico
RUN apt-get update && apt-get install -y \
    gcc \
    libpq-dev \
    curl \
    wget \
    gnupg \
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
RUN pip install --upgrade pip setuptools wheel \
    && pip install --no-cache-dir --retries 10 --prefer-binary -r requirements-whisper.txt \
    && pip install --no-cache-dir --retries 10 --prefer-binary -r requirements.txt

# NLTK punkt (sentence splitting) — evita download em runtime
RUN python -c "import nltk; nltk.download('punkt', quiet=True); nltk.download('punkt_tab', quiet=True)"

# Instalar Playwright e navegadores
RUN playwright install --with-deps

# Baixar modelo Whisper base (cache para primeira execução)
RUN python -c "import whisper; whisper.load_model('base')" || echo "Whisper será baixado no primeiro uso"

COPY . .

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
