# syntax=docker/dockerfile:1
FROM python:3.12-slim AS builder
WORKDIR /app
RUN pip install --no-cache-dir uv
COPY pyproject.toml uv.lock ./
COPY src ./src
RUN uv sync --frozen --no-dev --no-editable

FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PATH="/app/.venv/bin:$PATH" TZ=UTC
RUN groupadd --gid 1000 receiver \
    && useradd --uid 1000 --gid receiver --no-create-home --shell /usr/sbin/nologin receiver \
    && mkdir /data && chown receiver:receiver /data
COPY --from=builder /app/.venv /app/.venv
USER receiver
EXPOSE 8100
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8100/health/ready', timeout=3)"
CMD ["python", "-m", "biometric_receiver"]
