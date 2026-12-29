# Multi-stage Docker build: Stage 1 builds React/Vite SPA, Stage 2 runs Python 3.12 FastAPI single-origin server
FROM node:22-alpine AS frontend-builder
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8791 \
    HOST=0.0.0.0 \
    APP_ENV=production \
    ENABLE_EXTERNAL_LLM=false

WORKDIR /app

COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

COPY backend/ ./backend/
COPY --from=frontend-builder /app/frontend/dist ./frontend/dist

# Regenerate deterministic read-only SQLite database inside container build for full reproducibility
RUN python backend/scripts/generate_data.py

EXPOSE 8791

CMD ["sh", "-c", "uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port ${PORT:-8791}"]
