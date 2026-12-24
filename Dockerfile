# Running Coach: immagine per il server (fase 4). Funziona su x86 e ARM (Oracle Ampere A1).
# Nessun dato e nessun segreto entra nell'immagine: dati in /data (volume), segreti in /run/secrets (file).

FROM node:22-alpine AS frontend
WORKDIR /src/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    TZ=Europe/Rome \
    RUNNING_COACH_DATA_DIR=/data/data \
    RUNNING_COACH_BACKUP_DIR=/data/backups \
    RUNNING_COACH_SECRETS_DIR=/run/secrets \
    RUNNING_COACH_FRONTEND_DIR=/app/frontend \
    RUNNING_COACH_REQUIRE_LOGIN=1
RUN apt-get update && apt-get install -y --no-install-recommends tzdata && rm -rf /var/lib/apt/lists/* \
    && useradd --uid 1000 --create-home coach
WORKDIR /app
COPY backend/ /app/backend/
RUN pip install -e /app/backend
COPY --from=frontend /src/frontend/dist /app/frontend
RUN mkdir -p /data && chown coach:coach /data
USER coach
EXPOSE 8765
HEALTHCHECK --interval=60s --timeout=5s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8765/api/health')"
CMD ["python", "-m", "running_coach", "serve", "--host", "0.0.0.0", "--port", "8765"]