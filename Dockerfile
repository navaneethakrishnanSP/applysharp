# One image: the backend serves the API and the built frontend on the same origin.
FROM node:22-alpine AS frontend
WORKDIR /app
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PORT=8000 STATIC_DIR=/app/static
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/app ./app
COPY --from=frontend /app/out ./static
RUN useradd --system applysharp
USER applysharp
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import os,urllib.request as u; u.urlopen(f'http://127.0.0.1:{os.environ[\"PORT\"]}/health')"
# Sessions and rate limits live in memory, so keep a single worker.
CMD ["sh", "-c", "exec uvicorn app.main:build --factory --host 0.0.0.0 --port $PORT --no-proxy-headers"]
