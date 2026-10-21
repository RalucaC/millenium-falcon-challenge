import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { Empire } from './empire.model';

/** Probability of success in percent, 0 to 100, already rounded by the backend (plan B5). */
export interface OddsResponse {
  odds: number;
}

@Injectable({ providedIn: 'root' })
export class OddsService {
  private readonly http = inject(HttpClient);

  /** POST /api/odds with the Empire data, as `{countdown, bounty_hunters}`. */
  computeOdds(empire: Empire): Observable<OddsResponse> {
    return this.http.post<OddsResponse>('/api/odds', empire);
  }
}
