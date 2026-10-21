# TODO

## Frontend improvements

### Cancel button while loading

**Problem:** while a file is processed, the upload is locked (spinner on the drop zone). If
processing hangs, either in the frontend (e.g. reading or parsing a very large file) or in the
backend (slow or stuck `POST /odds`), the user has no way out except reloading the page.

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
