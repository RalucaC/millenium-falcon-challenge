# Build context: repository root (the backend installs ../odds-core).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app/backend

COPY odds-core /app/odds-core
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ .

# Build the app DB (db.sqlite3) from input/ into the image; at runtime every worker only reads it
# (plan B2). Changing input/ means rebuilding the image.
RUN python manage.py init_odds
ENV ODDS_SKIP_INIT=1

RUN useradd --system --no-create-home app && chown -R app /app/backend
USER app

EXPOSE 8000
# --no-control-socket: gunicorn's control socket lives in $HOME, and the app user has no home.
CMD ["gunicorn", "mysite.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "2", "--no-control-socket"]
