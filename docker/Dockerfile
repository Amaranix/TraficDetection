# Vigie : image unique CPU ou GPU
#   CPU : docker compose -f docker/docker-compose.yml up            puis http://localhost:8000
#   GPU : docker compose -f docker/docker-compose.yml --profile gpu up omniroute-gpu
# Les roues PyTorch embarquent CUDA : pas besoin d'une image de base nvidia/cuda.

# --- Interface React compilée ---
FROM node:22-alpine AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

# --- API et moteur d'analyse ---
FROM python:3.13-slim-bookworm

ARG REQUIREMENTS=requirements.txt
ARG TORCH_INDEX=https://download.pytorch.org/whl/cpu

# Bibliothèques système nécessaires à OpenCV
RUN apt-get update && apt-get install -y --no-install-recommends \
    libglib2.0-0 libgl1 libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt requirements-gpu.txt ./
RUN pip install --no-cache-dir -r ${REQUIREMENTS} --extra-index-url ${TORCH_INDEX}

COPY src/ ./src/
COPY configs/ ./configs/
COPY scripts/ ./scripts/
COPY --from=web /web/dist ./web/dist

# Modèle utilisé par configs/default.yaml, téléchargé au build (le volume models/ peut le remplacer)
RUN mkdir -p data/input data/output models \
    && python -c "from ultralytics import YOLO; YOLO('models/yolov8m.pt')"

ENV PYTHONUNBUFFERED=1
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/defaults')"

CMD ["uvicorn", "src.api:app", "--host", "0.0.0.0", "--port", "8000"]
