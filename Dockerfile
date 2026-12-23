# Stage 1: Build React + TypeScript Atelier Web Studio frontend
FROM node:22-slim AS web-builder
WORKDIR /build/web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

# Stage 2: Python 3.12 + FFmpeg runtime for 2.5D rendering & FastAPI backend
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    GCP_PROJECT_ID=atelier-living-art \
    ATELIER_WORKSPACE=/app/workspace \
    PORT=8080

RUN apt-get update && \
    apt-get install -y --no-install-recommends ffmpeg && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY engine ./engine
COPY server ./server
COPY --from=web-builder /build/web/dist ./web/dist

# Copy optional local seed workspace if present in build context (always ignored in git)
RUN mkdir -p /app/workspace
COPY workspace /app/workspace

EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn server.app:app --host 0.0.0.0 --port ${PORT:-8080}"]
