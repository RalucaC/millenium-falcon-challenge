# GWS-owned, self-contained QA image for the Angular SSR server (fileSync: false).
# Keeps the Node SSR runtime (not static nginx) because server.ts proxies /odds to the backend.
FROM node:22-slim AS build

WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

# The SSR server bundle includes its dependencies, so only dist/ is needed at runtime.
FROM node:22-slim

ENV NODE_ENV=production \
    PORT=4000

WORKDIR /app
COPY --from=build /app/dist/angular-router-sample ./dist
# The node user is uid 1000, matching the GWS non-root security envelope.
USER node

EXPOSE 4000
CMD ["node", "dist/server/server.mjs"]
