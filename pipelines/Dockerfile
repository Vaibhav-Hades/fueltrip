FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends osmium-tool && rm -rf /var/lib/apt/lists/*
WORKDIR /repo
RUN pip install --no-cache-dir uv
COPY pyproject.toml uv.lock ./
COPY services/api services/api
COPY pipelines pipelines
COPY data data
RUN uv sync --frozen --no-dev --package fueltrip-pipelines
ENTRYPOINT [".venv/bin/fueltrip-pipelines"]
