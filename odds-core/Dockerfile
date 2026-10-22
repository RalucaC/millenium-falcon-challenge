# give-me-the-odds CLI. Build context: repository root.
# Same pinned base image as backend/Dockerfile: exact version and digest, so every build is identical.
FROM python:3.12.15-slim@sha256:cb33f7f771ecec2ef1225cf39b159591a040391bd73e4c01f00fdfc4c47611d2

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY odds-core /app/odds-core
RUN pip install --no-cache-dir /app/odds-core

RUN useradd --system --no-create-home app
USER app

WORKDIR /data
ENTRYPOINT ["give-me-the-odds"]
