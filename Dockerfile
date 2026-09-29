# Compila el cliente React en una etapa independiente de Node.
FROM node:22-alpine AS cliente
WORKDIR /cliente
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Ejecuta FastAPI y sirve el build SPA conservando static/ como cliente legado.
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && groupadd --system --gid 10001 gateway \
    && useradd --system --uid 10001 --gid gateway --home-dir /app --no-create-home gateway
COPY . .
COPY --from=cliente /cliente/dist /app/frontend/dist
RUN chown -R gateway:gateway /app
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=20s --timeout=5s --start-period=30s --retries=5 CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=3)"]
CMD ["sh", "-c", "alembic upgrade head && uvicorn main:app --host 0.0.0.0 --port 8000"]
