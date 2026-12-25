# Single-container demo: builds the React app, then serves it and the FastAPI model API on one port.

# --- Stage 1: build the web app ---
FROM node:20-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

# --- Stage 2: API runtime ---
FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
# Hugging Face Spaces runs containers as uid 1000; the live forecast writes to data/live_cache.
RUN useradd -m -u 1000 user
WORKDIR /app

COPY requirements-api.txt .
RUN pip install --no-cache-dir -r requirements-api.txt

# Only the files the API reads at runtime (~70 MB), not the full 3.5 GB data tree.
COPY --chown=user api/ api/
COPY --chown=user artifacts/multimodal_demo_v1/ artifacts/multimodal_demo_v1/
COPY --chown=user data/processed/multimodal_demo_v1/cohort_2023.parquet data/processed/multimodal_demo_v1/
COPY --chown=user data/reference/natural_earth/ data/reference/natural_earth/
COPY --chown=user data/live_cache/ data/live_cache/
COPY --chown=user --from=web /web/dist web/dist
USER user

EXPOSE 8080
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8080"]
