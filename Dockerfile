# QubitLab Production Multi-Stage Dockerfile (Render / Cloud Container Ready)
# Stage 1 builds the static Vite React frontend; Stage 2 runs the hardened FastAPI backend
# and serves the frontend bundle over the same origin with WebSocket support.

FROM node:20-alpine AS frontend-builder
WORKDIR /build/frontend

COPY frontend/package*.json ./
RUN npm ci

COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim AS runtime
WORKDIR /app/backend

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    ENVIRONMENT=production \
    COOKIE_SECURE=true \
    LOG_JSON=true \
    FRONTEND_DIST_DIR=/app/frontend/dist \
    PORT=8000

RUN apt-get update && apt-get install -y --no-install-recommends \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --shell /bin/sh qubitlab

COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ ./
COPY --from=frontend-builder /build/frontend/dist /app/frontend/dist

RUN sed -i 's/\r$//' /app/backend/start.sh \
    && chmod +x /app/backend/start.sh \
    && mkdir -p /app/backend/data /app/backend/data/backups \
    && chown -R qubitlab:qubitlab /app

USER qubitlab

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\", \"8000\")}/health/live').read()"

CMD ["/app/backend/start.sh"]
