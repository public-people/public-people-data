# Production image for public-people-data.
#
# Build:
#   docker build -t public-people-data .
#
# Run (Dokku supplies DATABASE_URL and the other production env vars):
#   docker run --rm -p 8000:8000 \
#     -e DATABASE_URL=... \
#     -e DJANGO_SECRET_KEY=... \
#     public-people-data

FROM python:3.14-slim AS builder

ENV PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/venv

# git is needed because django-popolo and multiple-django-popolo-sources are
# installed directly from GitHub.
RUN apt-get update \
    && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:0.13.6 /uv /uvx /bin/

WORKDIR /app

# Install dependencies before copying the app so this layer is cached.
COPY pyproject.toml uv.lock README.md LICENSE ./
RUN uv sync --locked --no-dev

COPY . .

# collectstatic needs Django settings to load, but no real secret or database.
RUN DJANGO_SECRET_KEY=build-only \
    DJANGO_DEBUG=false \
    /opt/venv/bin/python manage.py collectstatic --noinput


FROM python:3.14-slim AS runtime

ENV PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH"

RUN groupadd --gid 1001 django \
    && useradd --system --uid 1001 --gid django --home-dir /app django

COPY --from=builder --chown=django:django /opt/venv /opt/venv
COPY --from=builder --chown=django:django /app /app

WORKDIR /app
USER django

# Dokku detects EXPOSE and proxies the app's configured hostname to this port.
EXPOSE 8000

CMD ["gunicorn", \
     "--worker-class", "gevent", \
     "--bind", "0.0.0.0:8000", \
     "--access-logfile", "-", \
     "--error-logfile", "-", \
     "publicpeople.wsgi:application"]
