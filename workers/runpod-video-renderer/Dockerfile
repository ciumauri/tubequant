# Build a partir da raiz do repositório:
#   docker build -f workers/runpod-video-renderer/Dockerfile -t tubequant-runpod-video .
#
# Base CUDA + FFmpeg. MoviePy usa h264_nvenc quando TUBEQUANT_USE_NVENC=1 (padrão).

FROM nvidia/cuda:12.2.2-runtime-ubuntu22.04

RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    python3 \
    python3-pip \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY workers/runpod-video-renderer/requirements.txt /tmp/requirements.txt
RUN pip3 install --no-cache-dir -r /tmp/requirements.txt

# Código de vídeo compartilhado com a API (domínio + MoviePy)
COPY apps/api/app/video /app/app/video
RUN mkdir -p /app/app/video/infrastructure && \
    touch /app/app/__init__.py && \
    touch /app/app/video/__init__.py && \
    touch /app/app/video/infrastructure/__init__.py

COPY workers/runpod-video-renderer/main.py /app/main.py

ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1
ENV TUBEQUANT_USE_NVENC=1

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
