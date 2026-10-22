# Frontend Code Review

Review of the Angular frontend (`frontend/`) for correctness, potential bugs, production
readiness and code quality, followed by the fixes. Started from commit `54dd68d` (2026-10-21).
Follow-up work is tracked in [`docs/todo.md`](../todo.md).

## Summary

The app is a single page: the user uploads the Empire's `empire.json`, the browser validates it
with the same rules as the backend, sends it to `POST /api/odds` and shows the odds of success.
A Node (Express) server serves the prerendered page and forwards `/api/` to the Django backend,
so the browser talks to a single origin.

The domain logic was correct from the start (see [Already right](#8-already-right)). The review
found **12 bugs** (one race condition, the rest edge cases and UX issues) and a set of
production-readiness gaps (no security headers, health check, graceful shutdown, strict typing,
linting or meaningful tests). **11 of the 12 bugs and most production gaps are fixed.** Still open:
timeouts, which wait on measuring the backend (B5), and a few items better handled by the
platform (rate limiting, an error reporting service) — see [Open items](#7-open-items).

| Area | Before | After |
|---|---|---|
| Bugs | 12 found | 11 fixed, B5 open |
| Tests | 1 scaffold test, failing | 90 unit tests + 7 end-to-end tests, all passing |
| Type safety | default TypeScript | `strict`, `noUncheckedIndexedAccess`, `strictTemplates` |
| Security | no headers | CSP with script hashes, `helmet` headers, exact API proxy path |
| Operations | none | `/healthz`, Docker `HEALTHCHECK`, graceful shutdown, pinned image |

Legend: ✅ fixed · ⬜ open · 🟡 partly done or accepted

## How to verify

```bash
cd frontend
npm run lint          # ESLint, including template accessibility rules
npm run format:check  # Prettier
npm run test:ci       # 90 unit tests (Vitest)
npm run e2e           # 7 end-to-end tests (Playwright), starts the stack with Docker Compose
```

## 1. Bugs found

Severity: **High** = wrong result or broken flow a user can hit · **Medium** = real defect with
limited impact · **Low** = edge case or minor UX issue.

| # | Severity | Problem | Fix | |
|---|---|---|---|---|
| B1 | High | Race condition: a slow file read could finish after a newer one and overwrite it; the old request was never cancelled | Each load gets an id and stale results are dropped; `submit()` cancels the pending request; the upload is locked while processing | ✅ |
| B2 | High | The only test was the Angular scaffold test, and it failed | Replaced, and the real code is now tested ([§5](#5-tests)) | ✅ |
| B3 | Medium | A file dropped next to the drop zone made the browser open it and leave the app | `document`-level `dragover`/`drop` handlers block drops outside the zone | ✅ |
| B4 | Medium | Every error except a well-formed 400 read "Could not reach the server" | Shared `core/api-error.ts`: a message per status code plus the backend's own messages ([details](#b4-b8-api-error-messages)) | ✅ |
| B5 | High | No timeout in the browser or the proxy; with the upload lock, a hanging request locks the page | Open: depends on backend measurements ([details](#b5-timeouts)) | ⬜ |
| B6 | Medium | Any file was read and parsed, however large, which can freeze the tab | Files over 2 MB are rejected before reading (a file at the backend limits is under 1 MB) | ✅ |
| B7 | Low | `Number.isInteger` accepted integers too large to send safely (above 2^53, `1e21`) | `Number.isSafeInteger` check | ✅ |
| B8 | Low | Unexpected error bodies produced messages like `0: …` or `[object Object]` | Only string messages of an `errors` object are shown | ✅ |
| B9 | Low | The drop zone highlight flickered when the pointer crossed its child elements | `dragleave` ignored when moving onto a child | ✅ |
| B10 | Low | `favicon.ico` was referenced but missing | Favicon added (PNG and ICO) | ✅ |
| B11 | Low | The proxy matched any path starting with `/odds` (`/oddsX`, `/odds/...`) | API moved to `/api/` in Django and the frontend; the proxy forwards only `/api/` | ✅ |
| B12 | Low | Errors sat inside two live regions, so screen readers could announce them twice | One polite live region | ✅ |

### B4, B8: API error messages

`toApiError` returns `{ status, message, serverMessages }`: a default message for the status code
with the code (e.g. "The request was invalid. (HTTP 400)"), followed by the backend's own
messages, and logs the original error. The messages were designed from what the stack actually
sends:

| Source | Status | Body |
|---|---|---|
| Django: invalid data or invalid JSON | 400 | `{"errors": {"<field>": "<message>"}}` |
| Django: wrong method or content type | 405, 415 | `{"errors": {"": "<message>"}}` |
| Django: unexpected exception | 500 | `{"errors": {"": "internal error"}}` |
| gunicorn: worker timeout (30 s) | 500 | HTML |
| Proxy: Django down or connection reset | 504 | plain text |
| No response | 0 | none |

### B5: Timeouts

- Reproduced: gunicorn's default 30 s timeout (not configured in `backend/Dockerfile`) kills a
  slow request and answers an HTML 500, so a slow computation does not hang the page forever.
- The page can still hang when requests queue behind the 2 workers, when the backend accepts
  the connection but never answers (the proxy has no timeout), or if a deployment raises the
  gunicorn timeout.
- The algorithm may need more than 30 s on large inputs, so the limits must come from
  measurements: [measure, then maybe move to a background job](../todo.md#measure-the-odds-computation-on-large-data-then-move-it-to-a-background-job-if-needed).
  Each outer timeout must be longer than the inner one: gunicorn < proxy < browser.

## 2. Production readiness

| Area | Finding | Change | |
|---|---|---|---|
| Security | No security headers; `X-Powered-By` sent | `helmet` headers. The Content Security Policy allows the page's inline scripts by `sha256` hash, computed from the built pages at startup (Angular's `autoCsp` does not work with SSR). Checked in Chrome: no violations | ✅ |
| Security | Production host not allowed (SSR host check) | `millenium-falcon.getwebstack.com` in `angular.json`; `NG_ALLOWED_HOSTS=localhost` for local runs | ✅ |
| Proxy | Client IP lost | `xfwd`: Django receives `X-Forwarded-*` headers | ✅ |
| Proxy | Proxy errors not logged | Logged through a plugin (setting `on.error` would disable the default 504 answer) | ✅ |
| Proxy | No timeout | See B5 | ⬜ |
| Proxy | No rate limiting or body size limit | Better placed at the gateway or load balancer | ⬜ |
| Caching | All static files cached for a year, even non-hashed ones | Hashed files cached for a year (`immutable`), the rest revalidated (`no-cache`) | ✅ |
| Operations | No health check | `GET /healthz`, used by the Docker `HEALTHCHECK` | ✅ |
| Operations | `docker stop` waited for the kill timeout | `SIGTERM`/`SIGINT` handled: running requests finish, then exit (stop takes ~0.3 s) | ✅ |
| Docker | Base image not pinned | `node:22.23.4-slim`, one build argument for both stages | ✅ |
| Docker | Build context included `.git` and other files | `.dockerignore` extended | ✅ |
| Dependencies | `npm audit`: 3 high in production dependencies | `http-proxy-middleware` updated to 3.0.7. `braces` has no patched version and is accepted: it is only reached for glob paths, and the proxy uses a plain string | 🟡 |
| Dependencies | Dev only: `vite` 8.3.0, pinned by `@angular/build` 22.2.3 | Wait for the next Angular patch, or force `vite` 8.3.4 with npm `overrides` | ⬜ |
| Observability | API failures not logged | Logged to the console with the full error | ✅ |
| Observability | No error reporting service | Sentry or similar | ⬜ |

## 3. Code quality and tooling

| Finding | Change | |
|---|---|---|
| Strict typing off | `strict`, `noUncheckedIndexedAccess`, `strictTemplates`, `typeCheckHostBindings`; the 6 resulting errors fixed without `!` assertions | ✅ |
| No linter | ESLint (`angular-eslint`), including template accessibility rules | ✅ |
| No CI scripts | `lint`, `test:ci`, `format`, `format:check`, `e2e` | ✅ |
| Inconsistent formatting | Prettier applied to the whole project | ✅ |
| Scaffold leftovers (`angular-router-sample` name, unused code, empty files, debug logs) | Renamed to `millenium-falcon`, leftovers removed | ✅ |
| Error handling inside the feature service | Moved to a reusable `core/api-error.ts` | ✅ |
| Two status signals (`status`, `apiStatus`) allow invalid combinations | One discriminated union for the page state | ⬜ |
| The component reads, parses and submits itself | Move the flow into a service or an RxJS `switchMap` pipeline | ⬜ |
| `empire.model.ts` mixes types and validation; uses `in` for key checks | Split the file; use `Object.hasOwn` | ⬜ |
| Comments refer to the plan (`plan F3`, `plan B5`) | State the rule itself | ⬜ |
| API URL hard-coded in the service | Inject it (`API_BASE_URL` token) | ⬜ |

## 4. User experience added

- The upload is locked with a spinner while a file is processed, so a second upload cannot
  start; the drop zone shows the file size limit.
- A page description (`<meta name="description">`) and a favicon.

## 5. Tests

**Unit tests (90, Vitest):**

| File | Tests | Covers |
|---|---|---|
| `odds/empire.model.spec.ts` | 35 | every validation rule and limit, safe integers, all errors reported together |
| `core/api-error.spec.ts` | 29 | message per status code, fallbacks, server messages, unexpected bodies, logging |
| `odds/odds-page.spec.ts` | 23 | upload lock, odds display, validation errors, size and extension checks, drag and drop, API errors, cancel on destroy |
| `app.spec.ts` | 2 | the app starts; `/` shows the odds page |
| `odds/odds.service.spec.ts` | 1 | `POST /api/odds` with the Empire data |

The tests were checked by breaking the code on purpose (safe-integer check, stray-drop handler,
4xx message, size limit): each change made at least one test fail.

**End-to-end tests (7, Playwright)** run against the real stack (Node server, proxy and Django,
started with Docker Compose):

- the four challenge examples (`fixtures/examples`) give their expected odds: 0, 81, 90, 100%,
  with no console errors or CSP violations;
- an invalid file lists its errors without calling the API;
- the proxy forwards requests and Django's validation errors;
- the security headers and `/healthz` are served.

## 6. Decisions

- **Keep the Node server.** Every route is prerendered, so Node does not render pages per
  request. It is kept because it serves the page and the API from one origin and holds the
  security headers, caching and health check in one place. A static build behind nginx or an
  ingress stays an option and would still be a single-page app.
- **Validation differs from the backend in two documented cases.** JavaScript reads `6.0` as `6`
  (the API only ever receives `6`), and integers above 2^53 are rejected because they cannot be
  sent without losing precision.
- **No shared validation cases with `odds_core`.** The frontend rules are tested on their own;
  the limits copied from `odds_core` are not checked against the backend automatically.

## 7. Open items

| Item | Where |
|---|---|
| Timeouts in the browser and the proxy (B5) | after [measuring the backend](../todo.md#measure-the-odds-computation-on-large-data-then-move-it-to-a-background-job-if-needed) |
| Cancel button while loading | [todo](../todo.md#cancel-button-while-loading) |
| Retry button after an API error | frontend |
| Django production settings (`DEBUG`, `ALLOWED_HOSTS`, `SECRET_KEY`) | [todo](../todo.md#production-settings-for-django) |
| Rate limiting, error reporting service, `vite` update | §2 |
| Refactoring suggestions | §3 |

## 8. Already right

- Validation matches `odds_core/empire.py`: same fields, limits, messages and field paths.
- Only `countdown` and `{planet, day}` are sent; unknown keys are dropped.
- Odds bands are exact for `100 * 0.9^k`: `0` = unreachable, `100` = safe, anything else = risky.
- Tiny odds (`0.004498`, `5e-324`) show as `< 0.01%`, never as `0%`.
- Choosing the same file again works, and requests are cancelled when the page is closed.
- SSR safe: browser-only APIs are used only in event handlers.
