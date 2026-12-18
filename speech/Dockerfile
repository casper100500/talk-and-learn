FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HF_HOME=/models/huggingface \
    UV_PROJECT_ENVIRONMENT=/usr/local \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# Dependencies are locked in uv.lock. The NVIDIA GPU build (compose.gpu.yaml) also
# installs the "gpu" extra: CUDA 12 cuBLAS and cuDNN 9 for faster-whisper.
ARG WHISPER_GPU=0
COPY pyproject.toml uv.lock ./
RUN if [ "$WHISPER_GPU" = "1" ]; then \
        uv sync --frozen --no-install-project --extra gpu; \
    else \
        uv sync --frozen --no-install-project; \
    fi
ENV LD_LIBRARY_PATH=/usr/local/lib/python3.12/site-packages/nvidia/cublas/lib:/usr/local/lib/python3.12/site-packages/nvidia/cudnn/lib

COPY app.py .

EXPOSE 9000
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "9000"]
