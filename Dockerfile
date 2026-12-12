# ---- stage 1: build the React frontend ----
FROM node:20-slim AS web
WORKDIR /web
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# ---- stage 2: Python backend that also serves the built frontend ----
FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1
COPY pyproject.toml requirements.txt README.md ./
COPY disastermesh ./disastermesh
RUN pip install --no-cache-dir . -r requirements.txt
COPY server ./server
COPY --from=web /web/dist ./frontend/dist
EXPOSE 8000
CMD ["sh", "-c", "uvicorn server.api:app --host 0.0.0.0 --port ${PORT:-8000}"]
