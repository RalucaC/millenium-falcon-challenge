# TODO

## Frontend improvements

### Cancel button while loading

**Problem:** while a file is processed, the upload is locked (spinner on the drop zone). If
processing hangs, either in the frontend (e.g. reading or parsing a very large file) or in the
backend (slow or stuck `POST /api/odds`), the user has no way out except reloading the page.

**Wanted:** a **Cancel** button on the drop zone, shown only while loading, that:

- cancels the API call, if one is in progress;
- cancels the file processing (reading / parsing), if it is still running;
- unlocks the upload and returns the page to its initial state (or shows "Cancelled"), so the
  user can choose another file right away.

**Implementation notes:**

- API call: unsubscribing `this.request` aborts the HTTP request in the browser
  (`withFetch()` uses an `AbortController`). The backend does not know about it and finishes
  its computation anyway; stopping that would need server-side support.
- File read: `file.text()` cannot be aborted. Cancelling means ignoring its result: bump the
  `loadId` counter, the same mechanism that already discards stale reads (review item B1).
  `JSON.parse` runs synchronously on the main thread, so a huge file still freezes the tab
  during parsing; the file size limit (review item B6) or parsing in a Web Worker is what
  really prevents that.
- The button sits inside the `<label class="drop-zone">`: its click handler must call
  `preventDefault()` / `stopPropagation()` so it does not open the file picker.
- Complements, does not replace, the request timeout (review item B5): the timeout recovers
  automatically, the button lets the user decide sooner.
- Tests: cancel during the read (result ignored, upload unlocked), cancel during the API call
  (request cancelled, no result shown, upload unlocked).

## Backend improvements

### Measure the odds computation on large data, then move it to a background job if needed

**Problem:** `POST /api/odds` computes the odds inside the HTTP request. The algorithm is suspected
to be slow on large inputs, and the request is cut at **30 s** by gunicorn's default worker
timeout (verified, see review item B5): the worker is killed and the user gets an HTML 500. The
frontend and proxy timeouts (B5) cannot be chosen until the real computation time is known.

**Step 1: measure.**

- Build large inputs: a big `universe.db` (many planets and routes, long travel times), a
  high `autonomy`, `countdown` up to `MAX_COUNTDOWN` (100,000) and up to `MAX_BOUNTY_HUNTERS`
  (10,000) bounty hunters spread over the planets on the paths.
- Time each part separately: `init_odds` (app DB build), phase 1 and phase 2 of
  `get_encounters`, for best, typical and worst cases (e.g. many hunters on the cheapest paths,
  so phase 2 runs).
- Measure with the production server (gunicorn in the backend image), not only in unit tests,
  and record memory use as well as time.
- Write down the results and the maximum computation time `T` the service must support.

**Step 2: decide.**

- `T` below ~1 minute: keep the synchronous request. Set gunicorn `--timeout T`, the SSR proxy
  `proxyTimeout` slightly above `T` and the browser timeout slightly above that (each outer
  layer waits longer than the one inside it), all configurable by environment variables.
- `T` of minutes, or unbounded: move the computation to a background job (step 3).

**Step 3 (if needed): background job processing.**

- `POST /api/odds` validates the Empire data, starts a job and answers `202 Accepted` with a job id.
- `GET /api/odds/jobs/{id}` returns the job status (`pending`, `running`, `done` with the odds,
  `failed` with an error).
- `DELETE /api/odds/jobs/{id}` cancels the job and stops the computation (needed by the frontend
  Cancel button, which today can only cancel the HTTP request).
- Run jobs in a worker process (e.g. a task queue such as Celery or RQ with Redis, or a simple
  process pool for a single instance), with a per-job time limit, a limit on concurrent jobs,
  and cleanup of old results.
- Frontend: poll the job status (or use server-sent events) instead of waiting on one request;
  the upload lock and spinner stay until the job ends or is cancelled.
- Update the API docs, `docker-compose.yml` (worker and queue services) and the production
  architecture (`docs/prod_architecture.md`).

### Production settings for Django

**Problem:** `backend/mysite/settings.py` runs with `DEBUG = True` (unknown `/api/...` paths show
Django's debug page, which lists the URL patterns), `ALLOWED_HOSTS = ["*"]` and a hard-coded
`SECRET_KEY`.

**Wanted:** read them from environment variables, with production values:

- `DEBUG = False`;
- `ALLOWED_HOSTS = ["millenium-falcon.getwebstack.com"]` (the SSR proxy forwards the browser's
  `Host` header unchanged), plus `localhost` / `backend` for local runs and Docker Compose;
- `SECRET_KEY` from a secret, not the repository;
- if the client IP is needed (logs, rate limiting), read it from `X-Forwarded-For` (set by the SSR
  proxy), trusting only the last hop.
