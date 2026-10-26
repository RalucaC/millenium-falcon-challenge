# Development image for Docker Compose: runserver with autoreload. Compose mounts backend/ and
# odds-core/src/, so code changes apply without a rebuild; requirements.txt changes need `--build`.
FROM python:3.12.15-slim@sha256:cb33f7f771ecec2ef1225cf39b159591a040391bd73e4c01f00fdfc4c47611d2

# odds-core has no dependencies: imported from its sources, no install.
# The app DB is built at startup in /tmp, not in the mounted backend/.
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/odds-core/src \
    ODDS_APP_DB=/tmp/db.sqlite3

WORKDIR /app/backend

COPY backend/requirements.txt .
RUN pip install --no-cache-dir --require-hashes -r requirements.txt

COPY odds-core/src /app/odds-core/src
COPY backend/ .

EXPOSE 8000
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
