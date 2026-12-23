FROM python:3.12-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy

WORKDIR /app

RUN pip install --no-cache-dir uv

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY app ./app

FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/app/src \
    PATH=/app/.venv/bin:$PATH \
    STUDY_DATA_DIR=/app/study_data

WORKDIR /app

RUN useradd --create-home --shell /bin/sh appuser \
    && mkdir -p /app/study_data \
    && chown -R appuser:appuser /app/study_data

COPY --from=builder --chown=appuser:appuser /app /app

USER appuser

EXPOSE 8000

CMD ["uvicorn", "presentation.main:app", "--host", "0.0.0.0", "--port", "8000"]
