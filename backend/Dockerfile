# syntax=docker/dockerfile:1.7
FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
COPY --from=ghcr.io/astral-sh/uv:0.11 /uv /usr/local/bin/uv
# pmtiles CLI (map package builds). Pinned release.
ARG PMTILES_VERSION=1.31.2
ADD https://github.com/protomaps/go-pmtiles/releases/download/v${PMTILES_VERSION}/go-pmtiles_${PMTILES_VERSION}_Linux_x86_64.tar.gz /tmp/pmtiles.tgz
RUN tar -xzf /tmp/pmtiles.tgz -C /usr/local/bin pmtiles && rm /tmp/pmtiles.tgz
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY app ./app
COPY maps ./maps
COPY migrations ./migrations
COPY alembic.ini ./
RUN useradd --system --uid 10001 rova && mkdir -p /app/var/storage && chown -R rova /app/var
USER rova
ENV PATH="/app/.venv/bin:$PATH"
EXPOSE 8000
# X-Forwarded-For / -Proto are believed only from these peers (comma-separated addresses or CIDR ranges of your
# reverse proxy). Empty = none, so rate limits use the real connection address. Never set "*".
ENV FORWARDED_ALLOW_IPS=""
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
