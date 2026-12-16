FROM python:3.12-slim
WORKDIR /app/services/api
RUN pip install --no-cache-dir uv==0.10.8
COPY services/api/pyproject.toml services/api/uv.lock ./
RUN uv sync --frozen --no-dev
COPY services/api/app ./app
COPY services/api/migrations ./migrations
COPY services/api/alembic.ini ./alembic.ini
COPY ml/monitoring_reference.json /app/ml/monitoring_reference.json
ENV PATH="/app/services/api/.venv/bin:$PATH" PYTHONUNBUFFERED=1
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
