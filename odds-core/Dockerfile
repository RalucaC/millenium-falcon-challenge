# give-me-the-odds CLI. Build context: repository root.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY odds-core /app/odds-core
RUN pip install --no-cache-dir /app/odds-core

RUN useradd --system --no-create-home app
USER app

WORKDIR /data
ENTRYPOINT ["give-me-the-odds"]
