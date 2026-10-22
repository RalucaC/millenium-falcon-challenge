# Build context: repository root (the backend installs ../odds-core).
# GetWebStack builds an identical copy, .gws/services/backend/Dockerfile: change both together and
# check with `cmp backend/Dockerfile .gws/services/backend/Dockerfile` (the copy goes away with GWS).
# Pinned by version and digest, so every build uses the same base; update the tag and the digest together.
FROM python:3.12.15-slim@sha256:cb33f7f771ecec2ef1225cf39b159591a040391bd73e4c01f00fdfc4c47611d2

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app/backend

# requirements.txt is a lock file (exact versions and hashes, from requirements.in).
COPY backend/requirements.txt .
RUN pip install --no-cache-dir --require-hashes -r requirements.txt

# odds-core has no dependencies; installed as a regular package (not editable).
COPY odds-core /app/odds-core
RUN pip install --no-cache-dir --no-deps /app/odds-core

COPY backend/ .

# Build the app DB (db.sqlite3) from input/ into the image; at runtime every worker only reads it
# (plan B2). Changing input/ means rebuilding the image.
RUN python manage.py init_odds
ENV ODDS_SKIP_INIT=1

# Fixed uid: GetWebStack runs the pod as uid 1000, and it does no harm under Docker Compose.
ARG APP_UID=1000
RUN useradd --system --uid "$APP_UID" --no-create-home app && chown -R app /app/backend
USER app

EXPOSE 8000
# The image has no curl: the probe uses Python. A 503 (not ready) raises, so the exit code is 1.
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --start-interval=2s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/healthz', timeout=2)"]

# --no-control-socket: gunicorn's control socket lives in $HOME, and the app user has no home.
CMD ["gunicorn", "mysite.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "2", "--no-control-socket"]
