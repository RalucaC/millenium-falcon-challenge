import {
  AngularNodeAppEngine,
  createNodeRequestHandler,
  isMainModule,
  writeResponseToNodeResponse,
} from '@angular/ssr/node';
import express from 'express';
import helmet from 'helmet';
import { createProxyMiddleware } from 'http-proxy-middleware';
import { createHash } from 'node:crypto';
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';

const browserDistFolder = join(import.meta.dirname, '../browser');

/** True when running the built server (`node dist/.../server.mjs`, Docker), false under `ng serve`. */
const isBuiltServer = isMainModule(import.meta.url) || Boolean(process.env['pm_id']);

/** Angular's output file names end with an 8-character content hash, e.g. `main-2ISKH5YK.js`. */
const HASHED_FILE = /-[A-Z0-9]{8}\.\w+$/;

/** Cap on a graceful shutdown, below Docker's 10 s before it kills the process. */
const SHUTDOWN_TIMEOUT_MS = 8000;

/**
 * `'sha256-…'` sources for the inline scripts of the built pages (hydration event contract,
 * stylesheet loader). Every route is prerendered, so these scripts are fixed at build time and
 * can be allowed by hash; Angular's `autoCsp` cannot be used together with SSR.
 */
function inlineScriptHashes(folder: string): string[] {
  const hashes = new Set<string>();
  const pages = readdirSync(folder, { recursive: true, encoding: 'utf8' }).filter((file) =>
    file.endsWith('.html'),
  );
  for (const page of pages) {
    const html = readFileSync(join(folder, page), 'utf8');
    for (const [, attributes = '', body = ''] of html.matchAll(
      /<script([^>]*)>([\s\S]*?)<\/script>/g,
    )) {
      // External scripts are covered by 'self'; JSON blocks (`ng-state`) are never executed.
      if (attributes.includes('src=') || attributes.includes('application/json')) {
        continue;
      }
      hashes.add(`'sha256-${createHash('sha256').update(body).digest('base64')}'`);
    }
  }
  return [...hashes];
}

const app = express();
const angularApp = new AngularNodeAppEngine();

/**
 * Security headers. The CSP is only set on the built server: under `ng serve` there are no built
 * pages to hash, and the dev server injects its own scripts.
 */
app.use(
  helmet({
    contentSecurityPolicy:
      isBuiltServer && existsSync(browserDistFolder)
        ? {
            directives: {
              defaultSrc: ["'self'"],
              scriptSrc: ["'self'", ...inlineScriptHashes(browserDistFolder)],
              // Angular adds component styles in inline <style> elements.
              styleSrc: ["'self'", "'unsafe-inline'"],
              imgSrc: ["'self'", 'data:'],
              fontSrc: ["'self'"],
              connectSrc: ["'self'"],
              objectSrc: ["'none'"],
              baseUri: ["'self'"],
              formAction: ["'self'"],
              frameAncestors: ["'none'"],
              // HTTPS is terminated in front of this server; upgrading would break plain HTTP locally.
              upgradeInsecureRequests: null,
            },
          }
        : false,
  }),
);

/** Liveness check for Docker / orchestration: the server is up and answering. */
app.get('/healthz', (_req, res) => {
  res.json({ status: 'ok' });
});

/**
 * Forward the API (everything under `/api/`) to the Django backend (API_URL, e.g.
 * http://backend:8000), so the browser only ever talks to this origin. Registered before the
 * Angular handler. `pathFilter` is a prefix match and keeps the full path (mounting with
 * `app.use('/api', ...)` would strip it); the trailing slash keeps `/apiX` out. `xfwd` adds the
 * `X-Forwarded-*` headers, so Django can see the client IP.
 */
app.use(
  createProxyMiddleware({
    target: process.env['API_URL'] || 'http://localhost:8000',
    pathFilter: '/api/',
    xfwd: true,
    // Log proxy errors, so backend outages show in these logs. A plugin, not `on.error`: setting
    // `on.error` replaces the default plugin that answers the browser with a 5xx.
    plugins: [
      (proxyServer) => {
        proxyServer.on('error', (error, req) => {
          console.error(`Proxy error for ${req.method} ${req.url}: ${error.message}`);
        });
      },
    ],
  }),
);

/**
 * Serve static files from /browser. Hashed files never change, so they are cached for a year;
 * the others (favicons, pages) are revalidated on every use.
 */
app.use(
  express.static(browserDistFolder, {
    index: false,
    redirect: false,
    setHeaders: (res, path) => {
      res.setHeader(
        'Cache-Control',
        HASHED_FILE.test(path) ? 'public, max-age=31536000, immutable' : 'no-cache',
      );
    },
  }),
);

/**
 * Handle all other requests by rendering the Angular application.
 */
app.use((req, res, next) => {
  angularApp
    .handle(req)
    .then((response) => (response ? writeResponseToNodeResponse(response, res) : next()))
    .catch(next);
});

/**
 * Start the server if this module is the main entry point, or it is ran via PM2.
 * The server listens on the port defined by the `PORT` environment variable, or defaults to 4000.
 */
if (isBuiltServer) {
  const port = process.env['PORT'] || 4000;
  const server = app.listen(port, (error) => {
    if (error) {
      throw error;
    }

    console.log(`Node Express server listening on http://localhost:${port}`);
  });

  // Stop accepting connections and let running requests finish (e.g. on `docker stop`).
  for (const signal of ['SIGTERM', 'SIGINT'] as const) {
    process.once(signal, () => {
      console.log(`${signal} received, shutting down`);
      server.close(() => process.exit(0));
      setTimeout(() => process.exit(1), SHUTDOWN_TIMEOUT_MS).unref();
    });
  }
}

/**
 * Request handler used by the Angular CLI (for dev-server and during build) or Firebase Cloud Functions.
 */
export const reqHandler = createNodeRequestHandler(app);
