# TODO

## Frontend improvements

### Cancel button while loading

**Problem:** while a file is processed, the upload is locked. If processing hangs, in the frontend
(reading or parsing a very large file) or in the backend (a slow `POST /api/odds`), the user's only
way out is to reload the page.

**Solution:** a Cancel button, shown only while loading, that stops the API call or the file
processing in progress and returns the page to its initial state, so the user can pick another file
right away. It complements the request timeout: the timeout recovers on its own, the button lets the
user decide sooner.

## Backend improvements

### Long odds computations

**Problem:** `POST /api/odds` computes the odds inside the HTTP request. On large inputs the
computation may take longer than the server's request timeout (30 s), and the user then gets an
error instead of the odds. The right timeouts cannot be chosen until the real computation time is
known.

**Solution:**

1. **Measure** the computation time and memory on large, realistic inputs, with the production
   server, and set the longest time the service must support.
2. **If it stays short** (under about a minute): keep the request synchronous and align the
   timeouts of the server, the proxy and the browser, each outer layer waiting a bit longer than
   the one inside it.
3. **If it can take minutes:** run the computation as a background job. The API starts the job and
   returns its id right away, the frontend polls for the result, and a job can be cancelled (which
   also gives the Cancel button a way to stop the computation on the server).
