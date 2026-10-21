import { HttpErrorResponse } from '@angular/common/http';
import { toApiError } from './api-error';

function httpError(status: number, body: unknown = null): HttpErrorResponse {
  return new HttpErrorResponse({ status, error: body, url: '/api/odds' });
}

describe('toApiError', () => {
  let consoleError: ReturnType<typeof vi.spyOn>;

  beforeEach(() => {
    // toApiError logs every error; keep the test output clean and check the call instead.
    consoleError = vi.spyOn(console, 'error').mockImplementation(() => undefined);
  });

  afterEach(() => consoleError.mockRestore());

  describe('default message', () => {
    it.each([
      [400, 'The request was invalid.'],
      [401, 'The request was not authenticated.'],
      [403, 'The request was forbidden.'],
      [404, 'The requested resource was not found.'],
      [405, 'The request method is not allowed.'],
      [408, 'The request timed out. Please try again.'],
      [413, 'The request is too large.'],
      [415, 'The request media type is not supported.'],
      [429, 'Too many requests. Please wait and try again.'],
      [500, 'The server failed to process the request. Please try again later.'],
      [502, 'The service is unavailable (bad gateway). Please try again later.'],
      [503, 'The service is unavailable. Please try again later.'],
      [504, 'The service did not answer in time. Please try again later.'],
    ])('%i: "%s" with the status code', (status, message) => {
      expect(toApiError(httpError(status))).toEqual({
        status,
        message: `${message} (HTTP ${status})`,
        serverMessages: [],
      });
    });

    it.each([
      [418, 'The request was rejected. (HTTP 418)'],
      [501, 'The server failed to process the request. Please try again later. (HTTP 501)'],
      [302, 'Unexpected error. Please try again. (HTTP 302)'],
    ])('%i: falls back on the status class', (status, message) => {
      expect(toApiError(httpError(status)).message).toBe(message);
    });

    it('has no status code when there was no response', () => {
      expect(toApiError(httpError(0))).toEqual({
        status: 0,
        message: 'Could not reach the server. Check your connection and try again.',
        serverMessages: [],
      });
    });

    it('handles errors that are not HTTP errors', () => {
      expect(toApiError(new Error('boom'))).toEqual({
        status: null,
        message: 'Unexpected error. Please try again.',
        serverMessages: [],
      });
    });
  });

  describe('server messages', () => {
    it('lists the backend messages, with their field path', () => {
      const body = {
        errors: {
          countdown: 'is required',
          'bounty_hunters[1].day': 'must be an integer',
        },
      };

      expect(toApiError(httpError(400, body)).serverMessages).toEqual([
        'countdown: is required',
        'bounty_hunters[1].day: must be an integer',
      ]);
    });

    it('shows a message about the whole request without a path', () => {
      const body = { errors: { '': 'invalid JSON' } };

      expect(toApiError(httpError(400, body)).serverMessages).toEqual(['invalid JSON']);
    });

    it('keeps the server message of a 5xx', () => {
      const body = { errors: { '': 'internal error' } };

      expect(toApiError(httpError(500, body)).serverMessages).toEqual(['internal error']);
    });

    it.each([
      ['plain text (proxy error)', 'Error occurred while trying to proxy: /api/odds'],
      ['an HTML page', '<html><body>Internal Server Error</body></html>'],
      ['a DRF detail', { detail: 'Not found.' }],
      ['a list of errors', { errors: ['invalid JSON'] }],
      ['errors as a string', { errors: 'invalid JSON' }],
      ['an empty body', null],
    ])('has none for a body that is %s', (_, body) => {
      expect(toApiError(httpError(400, body)).serverMessages).toEqual([]);
    });

    it('skips messages that are not strings', () => {
      const body = { errors: { countdown: { nested: true }, day: 3, planet: 'must be a string' } };

      expect(toApiError(httpError(400, body)).serverMessages).toEqual(['planet: must be a string']);
    });
  });

  it('logs the original error', () => {
    const error = httpError(500);

    toApiError(error);

    expect(consoleError).toHaveBeenCalledWith('API request failed', error);
  });
});
