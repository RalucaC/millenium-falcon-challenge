import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { Empire } from './empire.model';

/** Placeholder response of the backend until the real `{"odds": x}` (plan B5). */
export interface OddsResponse {
  message: string;
  received: { countdown: number | null; bounty_hunters: number | null };
}

@Injectable({ providedIn: 'root' })
export class OddsService {
  private readonly http = inject(HttpClient);

  /** POST /odds with the Empire data, as `{countdown, bounty_hunters}`. */
  computeOdds(empire: Empire): Observable<OddsResponse> {
    return this.http.post<OddsResponse>('/odds', empire);
  }
}

/**
 * Turns a failed call into messages to show. A 400 carries `{"errors": {"<field path>": "<message>"}}`
 * (plan B5); anything else (other status, network error) gets one generic message.
 */
export function toErrorMessages(error: unknown): string[] {
  if (error instanceof HttpErrorResponse && error.status === 400) {
    const errors = (error.error as { errors?: unknown } | null)?.errors;
    if (typeof errors === 'object' && errors !== null) {
      return Object.entries(errors).map(([path, message]) =>
        path ? `${path}: ${String(message)}` : String(message),
      );
    }
  }
  return ['Could not reach the server. Please try again.'];
}
