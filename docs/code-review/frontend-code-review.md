# Frontend Code Review

- **Scope:** `frontend/` (Angular 22 SSR app: `src/`, `server.ts`, build/test config, `Dockerfile`)
- **Commit reviewed:** `54dd68d` (main)
- **Date:** 2026-10-21
- **Type:** read-only review, no code changes

## Fix status

Status markers used below: ✅ fixed · 🟡 partially fixed · ⬜ open.

| Item | Status | Change |
|---|---|---|
| B1 Race between overlapping reads | ✅ Fixed | Load token in `load()`/`fail()`, `submit()` cancels the previous request; the upload is also locked while busy (see below). Tests in `odds-page.spec.ts`. |
| Upload lock while processing (new, not in the original review) | ✅ Added | `busy` state: file input disabled, drops ignored, spinner shown until the file is processed and the API has answered. |
| §4.1 Scaffold names | 🟡 Partial | Renamed in `package.json`, `README.md` and the page `<title>`. Still `angular-router-sample` in `angular.json` (so the build output is still `dist/angular-router-sample`), in the frontend `Dockerfile` and in `app.spec.ts`. The `serve:ssr:millenium-falcon` script now points to `dist/millenium-falcon/...`, which does not exist until `angular.json` is renamed too. The unused `AppComponent.title` is still there. |
| B3 Drop outside the drop zone leaves the app | ✅ Fixed | Document-level `dragover`/`drop` handlers on the page: drags outside the zone show the "not allowed" cursor and their drop is ignored. |
| B4 Misleading message for server errors | ✅ Fixed | Moved to a shared `src/app/core/api-error.ts` (`toApiError`): a default message per status code (0, 400, 401, 403, 404, 405, 408, 413, 415, 429, 500, 502, 503, 504, then 4xx/5xx fallbacks) with the HTTP code, followed by the server's own messages. Server messages are kept for every status, 5xx included. |
| B8 Fragile parsing of 400 bodies | ✅ Fixed | Only string messages of an `errors` object are shown; arrays, nested objects or other bodies give no server messages, so only the default message for the status is shown. |
| B5 No timeouts | ⬜ Open, **more urgent** | With the upload lock, a hanging backend now locks the upload until the page is reloaded. |
| B2 Stale, failing test | ➡️ Moved | Removed from this review; tests are done at the end (see `docs/todo.md`). |
| Everything else | ⬜ Open | |

Other changes made since the review (not review items): `docker-compose.yml` now has
`develop.watch` sections, so `docker compose watch` rebuilds `frontend` / `backend` on source
changes.

## 1. Summary

The frontend is small and focused: a single page (`OddsPageComponent`) that reads an
`empire.json` file in the browser, validates it with the same rules as the backend
(`parseEmpire`), POSTs it to `/odds` and shows the result. An Express SSR server
pre-renders the page and proxies `/odds` to Django.

**Overall:** the domain code is good: clear, well-commented, typed, and the client-side
validation matches `odds_core/empire.py` closely. Modern Angular is used well (standalone
components, signals, `computed`, new control flow, `inject()`, lazy route).

The main gaps are around **production readiness**, not the core logic:

| Area | Rating | Notes |
|---|---|---|
| Correctness of domain logic | Good | Validation and odds bands match the backend contract. |
| Async / state handling | Needs work | Race condition between overlapping file reads (B1). |
| Tests | Poor | One stale test that fails; no tests for the real code. |
| Production hardening | Needs work | No timeouts, no security headers, no health check, scaffold leftovers. |
| Readability / cleanliness | Good | Small, consistent; a few leftovers and indentation drifts. |

Checks run during the review:

| Check | Result |
|---|---|
| `ng build` (production) | ✅ passes, 1 route pre-rendered |
| `ng test --watch=false` | ❌ 1 of 2 tests fails (`should render title`) |
| `tsc --noEmit --strict -p tsconfig.app.json` | ✅ no errors (the code is strict-clean, but strict mode is not enabled in config) |

## 2. Potential bugs

Severity: **High** = wrong result or broken flow a user can hit; **Medium** = real defect
with limited impact or likelihood; **Low** = edge case or minor UX issue.

| # | Severity | Status | Location | Issue |
|---|---|---|---|---|
| B1 | High | ✅ Fixed | `odds-page.ts:104-132` | Race between overlapping file reads: an older file can overwrite a newer one, and a request leaks |
| B3 | Medium | ✅ Fixed | `odds-page.html`, `odds-page.ts` | Dropping a file outside the drop zone makes the browser open the file and leave the app |
| B4 | Medium | ✅ Fixed | `odds.service.ts:25-35` → `core/api-error.ts` | Every non-400 failure is reported as "Could not reach the server" |
| B5 | Medium → High | ⬜ Open | `odds.service.ts:16-18`, `server.ts:21-26` | No timeout on the HTTP call or the proxy: the UI can stay on "Computing the odds…" forever (and, since the upload lock, the upload stays disabled) |
| B6 | Medium | ⬜ Open | `odds-page.ts:104-122` | No file size limit before `file.text()` + `JSON.parse` |
| B7 | Low | ⬜ Open | `empire.model.ts:102` | `Number.isInteger` accepts values the backend rejects (`1.0`, unsafe integers, `1e21`) |
| B8 | Low | ✅ Fixed | `odds.service.ts:28-31` → `core/api-error.ts` | Unexpected 400 body shapes produce odd messages (`0: …`, `[object Object]`) |
| B9 | Low | ⬜ Open | `odds-page.html:12-13` | `dragleave` fires when moving over child elements: the highlight flickers |
| B10 | Low | ⬜ Open | `index.html:8`, `public/` | `favicon.ico` is referenced but does not exist; `public/` is empty and untracked |
| B11 | Low | ⬜ Open | `server.ts:24` | Proxy `pathFilter: '/odds'` is a prefix match (`/odds-anything`, `/odds/...` also go to Django) |
| B12 | Low | ⬜ Open | `odds-page.html:30, 73, 85` | `role="alert"` nested inside an `aria-live="polite"` region: errors may be announced twice |

### B1 (High): race condition between overlapping file reads ✅ Fixed

> **Fix:** each `load()` takes a number from a `loadId` counter and, after `await
> file.text()`, stops if a newer load or an error (`fail()` also bumps the counter) has
> happened since. `submit()` now unsubscribes any pending request before sending a new one.
> In addition, the upload is locked while a file is read or its odds computed, so a second
> load can no longer start from the UI; the counter stays as a safety net. Regression tests:
> `frontend/src/app/odds/odds-page.spec.ts`.

`load()` is `async` and awaits `file.text()`. Nothing checks, after the `await`, that the
file is still the current one. Scenario:

1. User selects a large file **A** → `fileName = A`, `status = reading`, read of A starts.
2. Before A finishes, user selects **B** → `fileName = B`, `resetApi()`, read of B starts.
3. B resolves first → `empire = B`, `submit(B)` → `this.request = sub(B)`.
4. A resolves → `empire = A`, `submit(A)` → `this.request = sub(A)`. **`sub(B)` is never
   unsubscribed** (`submit()` overwrites `this.request` without cancelling it).

Result: the summary shows A's data under B's file name, and whichever response arrives
last wins, so the odds shown can belong to either file. The leaked subscription is also not
cancelled on destroy. The same issue exists when a multi-file drop (`fail(...)`) happens
during a read: the pending read later replaces the error with a "valid" state.

The comment on `resetApi()` ("its response can never overwrite a newer file's") is only true
for the HTTP part, not for the read part.

**Suggested fix:** keep a load token (counter or the `File` itself) and ignore results whose
token is no longer current after each `await`; make `submit()` cancel any existing request
itself. Alternatively, model the flow as an RxJS stream with `switchMap` (file → read →
parse → POST), which gives cancellation for free.

### B3 (Medium): dropping outside the drop zone leaves the app ✅ Fixed

> **Fix:** `OddsPageComponent` listens to `dragover` and `drop` on `document` (`host`
> bindings). Events coming from the drop zone are already `defaultPrevented` by its own
> handlers and are left alone; any other drag gets `preventDefault()` and
> `dropEffect = 'none'`, so the cursor shows that dropping is not allowed and a drop does
> nothing.

Only the `<label class="drop-zone">` calls `preventDefault()` on `dragover`/`drop`. If the
user releases the file a few pixels outside it, the browser's default action runs: it opens
(or downloads) the JSON file and navigates away from the app. Common fix: a
`document`-level `dragover`/`drop` listener that calls `preventDefault()` (or make the whole
page the drop target).

### B4 (Medium): misleading error message for server errors ✅ Fixed

> **Fix:** API error messages now come from a shared module, `src/app/core/api-error.ts`,
> instead of the odds service, so any future API call can reuse them.
>
> - `toApiError(error)` returns `{ status, message, serverMessages }`.
> - `message` is a default message for the status code followed by the code, e.g.
>   `The request was invalid. (HTTP 400)`. Codes with their own message: 0 (no response),
>   400, 401, 403, 404, 405, 408, 413, 415, 429, 500, 502, 503, 504. Other codes fall back to
>   "The request was rejected." (4xx), "The server failed to process the request…" (5xx) or
>   "Unexpected error…".
> - `serverMessages` are the backend's own messages from its error body
>   `{"errors": {"<path>": "<message>"}}`, shown after `message` as a list. They are kept for
>   every status, 5xx included (a backend crash shows `internal error`). Bodies with another
>   shape (the SSR proxy's plain text errors, HTML pages) give no server messages.
> - The page shows "The odds could not be computed. <message>" and lists the server messages
>   under it. `odds.service.ts` only makes the HTTP call now.
>
> What the backend and the proxy actually send (checked in `backend/odds/errors.py` and
> `http-proxy-middleware`):
>
> | Source | Status | Body |
> |---|---|---|
> | Django: invalid Empire data | 400 | `{"errors": {"bounty_hunters[1].day": "must be an integer", …}}` |
> | Django: malformed JSON | 400 | `{"errors": {"": "invalid JSON"}}` |
> | Django: wrong content type | 415 | `{"errors": {"": "must be sent as application/json"}}` |
> | Django: wrong method | 405 | `{"errors": {"": "Method \"GET\" not allowed."}}` |
> | Django: unexpected exception | 500 | `{"errors": {"": "internal error"}}` (details in the server log) |
> | Proxy: Django down, connection reset or timeout | 504 | plain text |
> | Proxy: other failure | 500 / 502 | plain text |
> | Browser: SSR server unreachable | 0 | none |
>
> - `toApiError` also logs the original error with `console.error('API request failed', error)`,
>   so the URL, status text and full response body stay available for diagnosis.
>
> Note: gunicorn's default worker timeout is 30 s; a computation that takes longer is killed
> and reaches the user as a 504.

The original error handling in `odds.service.ts` returned *"Could not reach the server. Please try again."* for any error
that is not a well-formed 400. That includes 500 (backend crash), 502/504 (proxy:
backend down), 413 (body too large), 415, 429, etc. The server *was* reached for most of
those. Suggestion: distinguish `status === 0` (network), `5xx` ("the server had a problem"),
and other 4xx; log the original error (`console.error` or an error reporter) so failures are
diagnosable.

### B5 (Medium → High): no timeouts

> **Update:** since the upload lock was added, a hanging request also keeps the upload
> disabled, and only a page reload recovers. This should be the next fix.

- `OddsService.computeOdds` has no `timeout()` operator.
- `createProxyMiddleware` has no `proxyTimeout` / `timeout`.

If the Django process hangs (e.g. a slow path search on a large universe), the user sees
"Computing the odds…" indefinitely, with no cancel or retry. Add a client-side timeout with a
clear message and a proxy timeout so sockets are not held forever.

### B6 (Medium): no file size limit

Any file with a `.json` name is fully read into memory and parsed on the main thread. A large
file (hundreds of MB) freezes or crashes the tab. The backend caps the payload at 10,000
bounty hunters, so a valid file is at most a few hundred KB. Checking `file.size` before
reading (e.g. reject > 1-2 MB with a clear message) is cheap and matches the existing
limits.

### B7 (Low): integer check differs from the backend

`checkInteger` uses `Number.isInteger`. JavaScript cannot tell `1` from `1.0`, so:

- `"countdown": 6.0` passes in the UI, is re-serialized as `6`, and the backend accepts it;
  the CLI (`odds_core`) would reject the same file. Harmless, but the comment
  "validates it with the backend rules" is not strictly true.
- Values above `Number.MAX_SAFE_INTEGER` lose precision silently (`day: 9007199254740993`
  becomes `…992`).
- `day: 1e21` passes the UI check, but `JSON.stringify` emits `1e+21`, which Python parses as
  a float, so the backend returns a 400 for a file the UI said was valid.

Using `Number.isSafeInteger` closes the last two; the first one is worth a comment.

### B8 (Low): fragile parsing of 400 bodies ✅ Fixed

> **Fix:** fixed together with B4 (`serverMessagesOf` in `src/app/core/api-error.ts`): only
> string values of an `errors` object (not an array) become server messages; anything else
> gives none, and the default message for the status is shown alone. The backend's exception handler also turns DRF errors such as `ParseError`
> into the same `errors` shape, so `{"detail": ...}` is never sent.

The original error handling accepted any object as `errors`. If the backend (or DRF itself, e.g. a parse
error returns `{"detail": "..."}`) sends a different shape:

- `errors` as an array → messages like `0: ...`, `1: ...`;
- nested objects → `field: [object Object]`;
- no `errors` key → falls through to the misleading generic message (B4).

Validate that values are strings and fall back to `detail` when present.

### B9 (Low): drag highlight flicker

`dragleave` fires when the pointer moves from the label onto its child `<span>`s; `dragover`
then sets `dragging` back to `true`. The class toggles on every boundary crossing, which can
flicker with the 0.15 s transition. Fix: ignore `dragleave` when `event.relatedTarget` is
inside the drop zone, or use a counter on `dragenter`/`dragleave`.

### B10 (Low): missing favicon and empty `public/`

`index.html` links `favicon.ico`, and `angular.json` copies assets from `public/`, but the
folder is empty and not tracked in git. Every page load produces a 404 for the favicon, and a
fresh clone has no `public/` folder at all.

### B11 (Low): proxy prefix match

`pathFilter: '/odds'` is a string prefix match in `http-proxy-middleware`, so `/oddsXYZ` or
`/odds/admin` are also forwarded to Django. Today Django only defines `/odds`, so the impact
is small, but in production the proxy should forward exactly the API surface it means to
expose (e.g. an exact match, or move the API under `/api/`). Note also that the backend runs
with `DEBUG = True` and `ALLOWED_HOSTS = ["*"]`, so any forwarded unknown path returns
Django's debug 404 page through the frontend origin (backend concern, but exposed via this
proxy).

### B12 (Low): double screen reader announcements

The `.status` section is `aria-live="polite"`, and the error blocks inside it also have
`role="alert"` (implicitly `aria-live="assertive"`). Some screen readers announce the error
twice. Pick one mechanism.

## 3. Correctness review (what is right)

These were checked against the backend contract and are correct:

- **Validation parity with `odds_core/empire.py`:** same required fields, same limits
  (`MAX_COUNTDOWN`, `MAX_BOUNTY_HUNTERS`), same messages and field paths
  (`bounty_hunters[1].day`), booleans rejected as integers, empty/blank planets rejected,
  all errors reported at once. Apart from B7, the UI and API agree.
- **Payload sanitizing:** only `countdown` and `{planet, day}` are sent; extra keys are
  dropped. Good.
- **Odds bands:** `compute_odds` returns `0` only when unreachable, `100` only when
  `k = 0`, and otherwise `100 * 0.9^k ≤ 90`, so the `0 / 100 / other` mapping to
  `unreachable / safe / risky` is exact.
- **Small odds display:** the backend can return values like `0.004498` or `5e-324`; the
  `< 0.01%` branch makes sure a reachable destination never reads as `0%`. Correct.
  (`${odds}%` would otherwise print `5e-324%`.)
- **Re-selecting the same file** works, because `input.value` is reset.
- **Request cancellation** on new file and on destroy (`DestroyRef`), except for B1.
- **SSR safety:** no browser APIs are used during render; `File`/`DataTransfer` are only
  touched in event handlers.

## 4. Production principles

### 4.1 Configuration and build

| Finding | Severity | Detail |
|---|---|---|
| Scaffold names everywhere (🟡 partially fixed, see Fix status) | Medium | Project, package and dist folder are `angular-router-sample`; page `<title>` is `AngularRouterSample`; `AppComponent.title` is unused. Users see "AngularRouterSample" in the browser tab. |
| TypeScript strict mode not enabled | Medium | `tsconfig.json` has no `"strict": true`, and `angularCompilerOptions` has no `strictTemplates`. The default Angular CLI config enables both. The code passes `--strict` today, but nothing stops regressions. Consider `noUncheckedIndexedAccess` too (`files[0]`). |
| No linter | Medium | Prettier is configured, but there is no ESLint (`angular-eslint`). No `lint` script. |
| No `format`/`lint`/`test:ci` scripts | Low | `npm test` runs in watch mode by default; CI needs `ng test --watch=false`. |
| `allowedHosts: []` + `NG_ALLOWED_HOSTS=localhost` | Medium | Correct for local Docker, but in production the real domain must be set, otherwise SSR host validation rejects requests (or falls back to CSR). Worth documenting in the README / deployment config. |
| Duplicated limits | Low | `MAX_COUNTDOWN` / `MAX_BOUNTY_HUNTERS` are copied from `odds_core`. Documented in a comment, which is good; a contract test (or a shared JSON schema) would prevent drift. |

### 4.2 SSR server (`server.ts`)

| Finding | Severity | Detail |
|---|---|---|
| No security headers | Medium | No CSP, `X-Content-Type-Options`, `Referrer-Policy`, `frame-ancestors` / `X-Frame-Options`, HSTS. `X-Powered-By: Express` is sent. Use `helmet` (with a CSP compatible with Angular) or set headers at the reverse proxy. |
| No proxy timeout / error logging | Medium | See B5. Proxy errors are not logged, so backend outages are invisible from the frontend logs. |
| Client IP not forwarded | Low | No `xfwd: true`, so Django sees every request as coming from the frontend container. This blocks per-client rate limiting and makes access logs useless. |
| No body size limit at the edge | Low | The proxy streams any body size to Django. Django has `DATA_UPLOAD_MAX_MEMORY_SIZE` (2.5 MB default), but limiting at the edge is cheaper. |
| No rate limiting | Low | `POST /odds` can be CPU heavy (path search). Rate limiting should exist at the proxy or gateway. |
| `maxAge: '1y'` on all static files | Low | Correct for hashed bundles, but it also applies to non-hashed files (e.g. a future `favicon.ico`, `/index.html` if requested directly). Use a long cache only for hashed files. |
| No compression | Low | No `compression` middleware. Usually done by the reverse proxy / CDN; should be decided explicitly. |
| No health endpoint / graceful shutdown | Low | No `/healthz` for container orchestration, no `SIGTERM` handling. With `node` as PID 1 in Docker, `docker stop` waits for the 10 s kill timeout. |

### 4.3 Docker

- Multi-stage build, `npm ci`, non-root `USER node`, only `dist/` copied: good.
- Missing `HEALTHCHECK`; no `init` (`tini` / `docker run --init`) for signal handling.
- Base image `node:22-slim` is not pinned to a digest or minor version; builds are not
  reproducible over time.
- `.dockerignore` does not exclude `.git`, `*.md`, `coverage`, which bloats the build context
  slightly.

### 4.4 Observability and error handling

- `provideBrowserGlobalErrorListeners()` is enabled, which is good, but errors only go to the
  console. There is no error reporting (Sentry or similar) and no `ErrorHandler`.
- ~~API failures are swallowed into a user message without logging the cause (B4).~~ ✅ Fixed:
  `toApiError` (`src/app/core/api-error.ts`) logs the original error to the console. Sending
  it to an error reporter is still open (point above).

### 4.5 Accessibility and UX

Good: the drop zone is a `<label>` wrapping a visually hidden but focusable input, with a
visible `:focus-within` outline; status is in a live region; text contrast on dark backgrounds
looks sufficient.

To improve:
- No way to retry after an API error other than re-selecting the file (add a "Try again"
  button).
- No visible loading indicator besides text; acceptable, but a spinner or `aria-busy` helps.
- `planetCount` counts raw strings, so `"Tatooine"` and `"Tatooine "` count as two planets.
  The backend has the same matching semantics, so this is consistent, but users may be
  surprised.
- No `<meta name="description">`.

## 5. Tests

Current state: one spec file (`app.spec.ts`), scaffold-generated, one test failing (`should render title`, it still expects the scaffold `<h1>`). There
is **no** coverage of the actual logic.

Recommended minimum, by value:

1. **`parseEmpire` unit tests** (pure function, easy): valid file; invalid JSON; non-object
   root; missing / wrong-type / out-of-range `countdown`; `bounty_hunters` missing, not a
   list, over the limit; hunter not an object; blank planet; boolean `day`; multiple errors
   reported together; extra keys stripped. Ideally share fixtures with `odds_core` tests to
   enforce parity.
2. **`toApiError`** (`core/api-error.ts`): each status with its default message, server messages
   from `errors`, other body shapes (plain text, arrays, nested objects), status 0, non-HTTP errors.
3. **`OddsPageComponent`** with `HttpTestingController`: valid file → POST → each band
   rendered; invalid file → errors and "and N more"; second file cancels the first request;
   **overlapping reads (B1)**; multi-file drop.
4. **Odds display**: `0`, `100`, `81`, `0.004498`, `5e-324`.
5. An end-to-end smoke test (Playwright) through the SSR server and proxy against the
   backend fixtures in `fixtures/examples/*` (`expected.json` already exists).

## 6. Readability and code cleanliness

**Strengths**

- Small, single-responsibility files: model + validation (`empire.model.ts`), HTTP
  (`odds.service.ts`), page (`odds-page.*`).
- Good naming (`oddsBand`, `hiddenErrorCount`, `resetApi`), typed string unions for states,
  discriminated union for `ParseResult`.
- Comments explain *why* (e.g. resetting `input.value`, `pathFilter` vs `app.use('/odds')`).
- CSS uses design tokens with a documented palette; component styles are scoped.

**Suggestions**

1. **Two state machines (`status` + `apiStatus`) plus 6 related signals.** Combinations like
   `status = 'invalid'` with `apiStatus = 'done'` are representable and must be reset by hand
   in three places (`load`, `fail`, `resetApi`). A single discriminated union, e.g.
   `{ kind: 'idle' } | { kind: 'reading', file } | { kind: 'invalid', file, errors } |
   { kind: 'computing', file, empire } | { kind: 'result', file, empire, odds } |
   { kind: 'apiError', file, empire, messages }`, makes invalid states impossible and
   simplifies the template.
2. **Component does orchestration directly.** Reading, parsing, submitting and cancelling
   could move into a small service or an RxJS pipeline (`switchMap`), which also fixes B1 and
   makes the flow testable without the DOM.
3. **`empire.model.ts` mixes types and validation.** Consider `empire.model.ts` (types,
   constants) and `empire.validation.ts` (`parseEmpire`). Use `Object.hasOwn` instead of
   `in` for key checks (avoids prototype-chain lookups; not exploitable here, but more
   precise).
4. **Inconsistent formatting**: `main.server.ts` and `app.routes.ts` use 4-space indentation
   against `.editorconfig` (2); trailing whitespace in `app.config.ts:10`; missing trailing
   commas in `app.config.server.ts` / `app.routes.server.ts`. Running Prettier on the whole
   project fixes these.
5. **Leftovers**: unused `title` signal in `AppComponent`; empty `app.css`; empty
   `imports: []` in `OddsPageComponent`.
6. **Plan references in comments** (`plan F3`, `plan B5`): helpful now, but they couple code
   to a document that may change. Prefer stating the rule itself.
7. **Hard-coded `/odds` URL** in the service: fine for a same-origin setup, but an
   injection token (`API_BASE_URL`) makes tests and future deployments easier.
8. **`MAX_ERRORS_SHOWN`** and the copy text in the template are fine; if i18n is ever
   needed, messages are spread across the template, the model and the service.

## 7. Prioritized action list

| Priority | Status | Action | Fixes |
|---|---|---|---|
| P0 | ✅ Done | Guard `load()` against stale reads; make `submit()` cancel the previous request | B1 |
| P0 | ⬜ Open | Add client and proxy timeouts (raised from P1: the upload lock depends on them) | B5 |
| P1 | 🟡 Partial | Rename the project/title, remove scaffold leftovers, add favicon | §4.1, B10 |
| P1 | ⬜ Open | Enable `strict` + `strictTemplates`; add ESLint and `lint`/`test:ci` scripts | §4.1 |
| P1 | ✅ Done | Improve error classification and logging | B4, B8 |
| P1 | ⬜ Open | Security headers, `xfwd`, exact proxy path, health check, signal handling | §4.2, §4.3, B11 |
| P2 | 🟡 Partial | Prevent page navigation on stray drops (✅ done); fix drag flicker; file size limit | B3, B6, B9 |
| P2 | ⬜ Open | Single state union for the page; extract orchestration | §6 |
| P3 | ⬜ Open | `Number.isSafeInteger`, a11y live-region cleanup, retry button | B7, B12, §4.5 |
