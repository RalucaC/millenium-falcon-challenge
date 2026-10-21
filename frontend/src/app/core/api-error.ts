import { HttpErrorResponse } from '@angular/common/http';

/** A failed API call as shown to the user: a default message for the status, then the server's. */
export interface ApiError {
  /** HTTP status, `0` when there was no response, `null` when it was not an HTTP error. */
  status: number | null;
  /** Default message for the status, with the status code, e.g. "The request was invalid. (HTTP 400)" */
  message: string;
  /** The server's own messages (`"<field path>: <message>"`), shown after `message`. */
  serverMessages: string[];
}

/** Default message for each status code the app can meet (backend, SSR proxy or network). */
const STATUS_MESSAGES: Record<number, string> = {
  0: 'Could not reach the server. Check your connection and try again.',
  400: 'The request was invalid.',
  401: 'The request was not authenticated.',
  403: 'The request was forbidden.',
  404: 'The requested resource was not found.',
  405: 'The request method is not allowed.',
  408: 'The request timed out. Please try again.',
  413: 'The request is too large.',
  415: 'The request media type is not supported.',
  429: 'Too many requests. Please wait and try again.',
  500: 'The server failed to process the request. Please try again later.',
  502: 'The service is unavailable (bad gateway). Please try again later.',
  503: 'The service is unavailable. Please try again later.',
  504: 'The service did not answer in time. Please try again later.',
};

/** Fallbacks for the codes not listed above, by status class. */
const CLIENT_ERROR_MESSAGE = 'The request was rejected.';
const SERVER_ERROR_MESSAGE = 'The server failed to process the request. Please try again later.';
const UNEXPECTED_MESSAGE = 'Unexpected error. Please try again.';

/**
 * Turns any error from an API call into an `ApiError`. The server's messages come from the
 * backend error body `{"errors": {"<field path>": "<message>"}}` (plan B5); other bodies (the
 * SSR proxy's plain text errors, HTML pages) give no server messages.
 */
export function toApiError(error: unknown): ApiError {
  // The user only sees the summary below; keep the full error (URL, body) for diagnosis.
  console.error('API request failed', error);
  if (!(error instanceof HttpErrorResponse)) {
    return { status: null, message: UNEXPECTED_MESSAGE, serverMessages: [] };
  }
  const { status } = error;
  const serverMessages = serverMessagesOf(error.error);
  if (status === 0) {
    return { status, message: defaultMessage(status), serverMessages };
  }
  return { status, message: `${defaultMessage(status)} (HTTP ${status})`, serverMessages };
}

function defaultMessage(status: number): string {
  const known = STATUS_MESSAGES[status];
  if (known !== undefined) {
    return known;
  }
  switch (Math.floor(status / 100)) {
    case 4:
      return CLIENT_ERROR_MESSAGE;
    case 5:
      return SERVER_ERROR_MESSAGE;
    default:
      return UNEXPECTED_MESSAGE;
  }
}

/** The `"<path>: <message>"` lines of a backend error body; empty if the body has another shape. */
function serverMessagesOf(body: unknown): string[] {
  const errors = (body as { errors?: unknown } | null)?.errors;
  if (typeof errors !== 'object' || errors === null || Array.isArray(errors)) {
    return [];
  }
  return Object.entries(errors)
    .filter((entry): entry is [string, string] => typeof entry[1] === 'string')
    .map(([path, message]) => (path ? `${path}: ${message}` : message));
}
