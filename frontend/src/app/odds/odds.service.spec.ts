import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { OddsResponse, OddsService } from './odds.service';

describe('OddsService', () => {
  let service: OddsService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    service = TestBed.inject(OddsService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('POSTs the Empire data to /api/odds and returns the odds', () => {
    const empire = { countdown: 7, bounty_hunters: [{ planet: 'Hoth', day: 6 }] };
    let response: OddsResponse | undefined;

    service.computeOdds(empire).subscribe((r) => (response = r));
    const request = http.expectOne('/api/odds');
    request.flush({ odds: 81 });

    expect(request.request.method).toBe('POST');
    expect(request.request.body).toEqual(empire);
    expect(response).toEqual({ odds: 81 });
  });
});
