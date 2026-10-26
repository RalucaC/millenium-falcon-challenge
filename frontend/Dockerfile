# Development image for Docker Compose: `ng serve` with live reload. Compose mounts src/ and
# public/, so code changes apply without a rebuild; package.json or config changes need `--build`.
# Production uses Dockerfile.production.
FROM node:22.23.4-slim

WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .

EXPOSE 4200
# proxy.conf.compose.json forwards /api/ to the backend container instead of localhost.
CMD ["npx", "ng", "serve", "--host", "0.0.0.0", "--proxy-config", "proxy.conf.compose.json"]
