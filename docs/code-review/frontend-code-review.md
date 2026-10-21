# Frontend Code Review

- **Scope:** `frontend/` (Angular 22 SSR app: `src/`, `server.ts`, build/test config, `Dockerfile`)
- **Commit reviewed:** `54dd68d` (main), 2026-10-21; fixes tracked below
- **Follow-up tasks:** [`docs/todo.md`](../todo.md)

Status: ✅ fixed · 🟡 partial · ⬜ open · ➡️ moved

## 1. Summary

A single page (`OddsPageComponent`) reads `empire.json` in the browser, validates it with the
backend rules (`parseEmpire`), POSTs it to `/odds` and shows the odds. An Express SSR server
pre-renders the page and proxies `/odds` to Django.

The domain code is good: typed, well commented, validation matches `odds_core/empire.py`, modern
Angular (standalone components, signals, new control flow). The gaps are production readiness
and tests.

| Area | Rating |
|---|---|
| Domain logic | Good |
| Async / state handling | Good after B1 and the upload lock |
| Tests | Poor: one stale scaffold test, no tests of the real code (deferred, §5) |
| Production hardening | Needs work: timeouts, security headers, health check |
| Readability | Good |

Other changes since the review: upload locked with a spinner while processing;
`docker compose watch` support (`develop.watch` in `docker-compose.yml`).

**Decision (2026-10-21): keep the Node SSR server.** Every route is prerendered, so Node is not
needed for rendering; it is kept because it gives one origin for the page and the API (proxy to
Django) and holds the security headers, caching and health check in one place. A static build
served by nginx or an ingress (still a single-page app) remains an option.

## 2. Potential bugs

| # | Severity | Status | Location | Issue |
|---|---|---|---|---|
| B1 | High | ✅ | `odds-page.ts` | Overlapping file reads: an older file could overwrite a newer one |
| B2 | High | ➡️ | `app.spec.ts` | Stale scaffold test fails; deferred to the end with the other tests (§5) |
| B3 | Medium | ✅ | `odds-page.ts` | A file dropped outside the drop zone made the browser leave the app |
| B4 | Medium | ✅ | `core/api-error.ts` | Every non-400 failure read "Could not reach the server" |
| B5 | High | ⬜ | `odds.service.ts`, `server.ts` | No client or proxy timeout; with the upload lock, a hang locks the page |
| B6 | Medium | ✅ | `odds-page.ts` | No file size limit before reading and parsing |
| B7 | Low | ✅ | `empire.model.ts` | `Number.isInteger` accepts values the backend rejects (`1e21`, unsafe integers) |
| B8 | Low | ✅ | `core/api-error.ts` | Unexpected error bodies gave messages like `0: …` or `[object Object]` |
| B9 | Low | ✅ | `odds-page.html` | `dragleave` on child elements makes the highlight flicker |
| B10 | Low | ✅ | `index.html`, `public/` | `favicon.ico` referenced but missing |
| B11 | Low | ✅ | `server.ts` | Proxy `pathFilter: '/odds'` was a prefix match (`/oddsX`, `/odds/...` also reached Django) |
| B12 | Low | ✅ | `odds-page.html` | `role="alert"` inside an `aria-live` region: errors may be announced twice |

### B1 ✅ Overlapping file reads

**Fix:** each `load()` takes an id (`loadId`) and drops its result if a newer load or an error
happened during `await file.text()`; `submit()` cancels any pending request. The upload lock
now also prevents a second load from the UI.

### B3 ✅ Drop outside the drop zone

**Fix:** `document`-level `dragover`/`drop` handlers block drops outside the zone ("not allowed"
cursor, nothing happens).

### B4 ✅ / B8 ✅ API error messages

**Fix:** shared `src/app/core/api-error.ts`. `toApiError(error)` returns
`{ status, message, serverMessages }`:

- `message`: a default message per status code with the code, e.g. `The request was invalid.
  (HTTP 400)`; 4xx/5xx fallbacks for other codes;
- `serverMessages`: the backend's `{"errors": {...}}` messages (string values only), shown after
  `message`, kept for 5xx too;
- the original error is logged with `console.error`.

What the backend and proxy send:

| Source | Status | Body |
|---|---|---|
| Django: invalid data / invalid JSON | 400 | `{"errors": {...}}` |
| Django: wrong method / content type | 405 / 415 | `{"errors": {"": "..."}}` |
| Django: unexpected exception | 500 | `{"errors": {"": "internal error"}}` |
| gunicorn: worker timeout (30 s) | 500 | HTML |
| Proxy: Django down or connection reset | 504 | plain text |
| No response | 0 | none |

### B5 ⬜ Timeouts

- Verified: gunicorn's default 30 s timeout (not configured in `backend/Dockerfile`) kills a
  slow request and answers an HTML 500, so a slow computation does not hang the UI forever.
- It still hangs if requests queue up (2 workers), if the backend never answers (no proxy
  timeout), or if a deployment raises the gunicorn timeout.
- The algorithm may need more than 30 s, so the timeouts depend on measurements:
  [measure, then maybe use a background job](../todo.md#measure-the-odds-computation-on-large-data-then-move-it-to-a-background-job-if-needed).
  Each outer timeout must be longer than the inner one (gunicorn < proxy `proxyTimeout` <
  browser).
- Related: [Cancel button while loading](../todo.md#cancel-button-while-loading).

### B6 ✅ File size limit

**Fix:** `load()` rejects files over `MAX_FILE_SIZE_MB` (2 MB, `empire.model.ts`) before reading
them: "must be at most 2 MB (this file is 300.0 MB)". A file at the backend limits is under
1 MB. The drop zone hint shows the limit.

### B10 ✅ Favicon

**Fix:** stormtrooper helmet: `public/favicon.png` (256 px, cropped to the helmet, transparent background) plus a
`favicon.ico` (16/32/48 px) generated from it, both linked in `index.html`. Favicons are not
hashed, so `maxAge: '1y'` (§4) keeps an old icon cached after a change.

### B11 ✅ API under `/api/`

**Fix:** the API moved to `POST /api/odds` in Django (`mysite/urls.py`: `path("api/", ...)`), the
service, the dev proxy (`proxy.conf.json`) and the SSR proxy (`pathFilter: '/api/'`), so the
path is the same everywhere. Only `/api/...` reaches Django (`/odds`, `/apiX` → Angular 404).
Still open (backend): `DEBUG = True`, so unknown `/api/...` paths show Django's debug 404 page.

### B12 ✅ Double announcements

**Fix:** removed `role="alert"` from the two error blocks; the `aria-live="polite"` status section
announces errors once, like the other status changes.

### B7 ✅ / B9 ✅ Small fixes

- **B7:** integers above `Number.MAX_SAFE_INTEGER` are rejected ("must be at most
  9007199254740991"); a comment explains why `6.0` passes (sent as `6`).
- **B9:** `onDragLeave` ignores moves onto a child of the drop zone (`relatedTarget` inside it).

## 3. Correct as is

- Validation parity with `odds_core/empire.py` (fields, limits, messages, field paths).
- Only `countdown` and `{planet, day}` are sent; extra keys are dropped.
- Odds bands: `0` = unreachable, `100` = safe, anything else = risky; exact for `100 * 0.9^k`.
- Tiny odds (`0.004498`, `5e-324`) show as `< 0.01%`, never `0%`.
- Re-selecting the same file works; requests are cancelled on destroy.
- SSR safe: browser APIs only in event handlers.

## 4. Production principles

| Area | Status | Finding |
|---|---|---|
| Build | ✅ | Scaffold names (`angular-router-sample`) renamed to `millenium-falcon` everywhere except `app.spec.ts` (§5) |
| Build | ✅ | `strict`, `noUncheckedIndexedAccess`, `strictTemplates`, `typeCheckHostBindings` enabled; 6 unchecked-index errors fixed without `!` |
| Build | ✅ | ESLint (`angular-eslint` 22, incl. template accessibility rules); scripts `lint`, `test:ci`, `format`, `format:check` |
| Build | ✅ | Production host `millenium-falcon.getwebstack.com` in `angular.json` `allowedHosts`; `NG_ALLOWED_HOSTS=localhost` adds local runs (the lists are joined). API on the same domain under `/api/`. Django side: [production settings](../todo.md#production-settings-for-django) |
| Build | ⬜ | Limits copied from `odds_core`; a contract test would prevent drift |
| SSR server | ✅ | Security headers with `helmet`; CSP with the inline scripts' `sha256` hashes, read from the built pages at startup (Angular `autoCsp` does not work with SSR); built server only, not under `ng serve`. No `X-Powered-By` |
| SSR server | ⬜ | No proxy timeout (B5) |
| SSR server | ✅ | Proxy errors logged (a plugin: `on.error` would disable the default 504 answer) |
| SSR server | ✅ | `xfwd`: Django gets `X-Forwarded-For/-Host/-Proto/-Port` (it must trust only the last hop) |
| SSR server | ⬜ | No rate limiting or body size limit at the edge |
| SSR server | ✅ | Hashed files cached 1 year (`immutable`), other files `no-cache` |
| SSR server | ✅ | `GET /healthz` → `{"status":"ok"}` |
| SSR server | ✅ | `SIGTERM`/`SIGINT`: stop accepting connections, finish running requests, exit (8 s cap) |
| Dependencies | ✅ | `npm audit fix`: `http-proxy-middleware` 3.0.5 → 3.0.7 (its advisories fixed) |
| Dependencies | 🟡 | Accepted: `braces` (via `micromatch`) has no patched version; only reached for glob `pathFilter`s, and ours is the plain string `/api/` |
| Dependencies | ⬜ | Dev only: `@angular/build` 22.2.3 pins `vite` 8.3.0 (`launch-editor`, Windows); update with the next Angular patch, or force `vite` 8.3.4 with npm `overrides` |
| Docker | ✅ | `HEALTHCHECK` calling `/healthz` with Node (no curl in the slim image) |
| Docker | ✅ | No `init` needed: `node` runs as PID 1 and handles `SIGTERM` itself (`docker stop` ≈ 0.3 s) |
| Docker | ✅ | Base image pinned to `node:22.23.4-slim` (`NODE_IMAGE` build arg, both stages) |
| Docker | ✅ | `.dockerignore` adds `.git`, `.gws`, `coverage`, `*.md` |
| Observability | 🟡 | API errors logged to the console (B4); no error reporting service (Sentry or similar) |
| UX | ⬜ | No retry after an API error |
| UX | ✅ | `<meta name="description">` added |
| UX | ✅ | Loading spinner while processing (upload lock) |

## 5. Tests (deferred to the end)

Today only the scaffold `app.spec.ts` (fails) and `odds-page.spec.ts` (upload lock, 4 tests).
To add:

1. `parseEmpire`: every validation rule; ideally shared fixtures with `odds_core`.
2. `toApiError`: each status, server messages, other body shapes, status 0, non-HTTP errors.
3. `OddsPageComponent`: each odds band, invalid file, "and N more", multi-file drop, stray drops.
4. Odds display: `0`, `100`, `81`, `0.004498`, `5e-324`.
5. End-to-end smoke test (Playwright) against `fixtures/examples/*`.

## 6. Readability

Strengths: small single-purpose files, clear names, typed state unions, comments that explain
why, CSS design tokens.

Suggestions:

1. Replace `status` + `apiStatus` and their related signals with one discriminated union, so
   invalid combinations cannot exist.
2. Move read → parse → submit into a service or an RxJS `switchMap` pipeline.
3. Split `empire.model.ts` into types and validation; use `Object.hasOwn` instead of `in`.
4. ✅ Prettier run on the whole project (`src/`, `angular.json`, `tsconfig.*.json`).
5. ✅ Leftovers removed: empty `app.css`, `imports: []`, debug `console.log`s, unused
   `favicon.webp`.
6. State rules in comments instead of `plan F3` / `plan B5` references.
7. Inject the API base URL (`API_BASE_URL` token) instead of hard-coding `/api/odds`.

## 7. Action list

| Priority | Status | Action | Items |
|---|---|---|---|
| P0 | ✅ | Stale reads, request cancellation, upload lock | B1 |
| P0 | ⬜ | Timeouts, after [measuring the backend](../todo.md#measure-the-odds-computation-on-large-data-then-move-it-to-a-background-job-if-needed) | B5 |
| P1 | ✅ | Error messages and logging | B4, B8 |
| P1 | ✅ | Rename, favicon | §4, B10 |
| P1 | ✅ | Exact proxy path | B11 |
| P1 | ✅ | Security headers (`helmet`), no `X-Powered-By` | §4 SSR |
| P1 | ✅ | `xfwd` (client IP to Django) | §4 SSR |
| P1 | ✅ | Log proxy errors | §4 SSR |
| P1 | ✅ | Long cache only for hashed files | §4 SSR |
| P1 | ✅ | `/healthz` endpoint and `SIGTERM` handling | §4 SSR |
| P1 | ✅ | `npm audit fix` (`braces` accepted, `vite` waits for Angular) | §4 Dependencies |
| P1 | ✅ | Docker: `HEALTHCHECK`, `init`, pinned base image, `.dockerignore` | §4 Docker |
| P1 | ✅ | `strict` + `strictTemplates`, ESLint, `lint` / `test:ci` scripts | §4 Build |
| P1 | ✅ | Real domain in `allowedHosts` (`millenium-falcon.getwebstack.com`) | §4 Build |
| P2 | ✅ | Stray drops, file size limit, drag flicker | B3, B6, B9 |
| P2 | ⬜ | [Cancel button](../todo.md#cancel-button-while-loading), retry button | B5, §4 |
| P2 | ⬜ | Single state union, extract orchestration | §6 |
| P3 | ✅ | Live-region cleanup, `Number.isSafeInteger`, Prettier, leftovers, meta description | B7, B12, §4, §6 |
| Last | ⬜ | Tests | B2, §5 |
