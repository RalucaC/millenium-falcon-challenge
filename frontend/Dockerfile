# Exact Node version for reproducible builds; update it on purpose (both stages use it).
ARG NODE_IMAGE=node:22.23.4-slim

FROM ${NODE_IMAGE} AS build

WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

# The SSR server bundle includes its dependencies, so only dist/ is needed at runtime.
FROM ${NODE_IMAGE}

ENV NODE_ENV=production \
    PORT=4000

WORKDIR /app
COPY --from=build /app/dist/millenium-falcon ./dist
USER node

EXPOSE 4000

# The slim image has no curl: Node itself calls the server's /healthz.
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD ["node", "-e", "fetch(`http://localhost:${process.env.PORT}/healthz`).then((r) => process.exit(r.ok ? 0 : 1), () => process.exit(1))"]

# Node runs as PID 1 and handles SIGTERM itself (graceful shutdown in server.ts).
CMD ["node", "dist/server/server.mjs"]
