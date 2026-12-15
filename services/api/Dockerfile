FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_SYSTEM_PYTHON=1
WORKDIR /repo
RUN pip install --no-cache-dir uv
COPY pyproject.toml uv.lock ./
COPY services/api services/api
COPY pipelines pipelines
RUN uv sync --frozen --no-dev --package fueltrip-api
EXPOSE 8000
# Run migrations, then serve. The API is stateless; scale horizontally behind HTTPS (D8).
CMD ["sh", "-c", "cd services/api && ../../.venv/bin/alembic upgrade head && cd /repo && .venv/bin/uvicorn fueltrip_api.main:app --host 0.0.0.0 --port 8000 --proxy-headers"]
