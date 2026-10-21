import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { MAX_FILE_SIZE } from './empire.model';
import { OddsPageComponent } from './odds-page';

/** A file whose read only completes when `resolve` is called, to control the order of reads. */
function deferredFile(name: string, content: string) {
  let resolve!: () => void;
  const read = new Promise<string>((r) => (resolve = () => r(content)));
  const file = { name, size: content.length, text: () => read } as unknown as File;
  return { file, resolve: () => resolve(), read };
}

/** A file that is read right away; `text` can be replaced to simulate failures. */
function file(name: string, content: string, overrides: Partial<File> = {}): File {
  return { name, size: content.length, text: async () => content, ...overrides } as File;
}

function empireJson(countdown: number, bountyHunters: unknown[] = []): string {
  return JSON.stringify({ countdown, bounty_hunters: bountyHunters });
}

/** Lets pending promises (file reads) settle. */
function settle(): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve));
}

describe('OddsPageComponent', () => {
  let fixture: ComponentFixture<OddsPageComponent>;
  // The tests drive the component's protected members, which a typed reference cannot reach.
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  let page: any;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [OddsPageComponent],
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    fixture = TestBed.createComponent(OddsPageComponent);
    page = fixture.componentInstance;
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  function select(file: File): void {
    page.onFileSelected({ target: { files: [file], value: '' } });
  }

  function drop(...files: File[]): void {
    // Shaped like a FileList: indexable, with `length` and `item()`.
    const fileList = Object.assign([...files], { item: (i: number) => files[i] ?? null });
    page.onDrop({ preventDefault: () => undefined, dataTransfer: { files: fileList } });
  }

  async function finishRead(file: ReturnType<typeof deferredFile>): Promise<void> {
    file.resolve();
    await file.read;
    await Promise.resolve();
  }

  function input(): HTMLInputElement {
    fixture.detectChanges();
    return fixture.nativeElement.querySelector('input[type=file]');
  }

  /** The rendered text of an element, with whitespace collapsed. */
  function text(selector: string): string {
    fixture.detectChanges();
    const element = fixture.nativeElement.querySelector(selector) as HTMLElement | null;
    return element?.textContent?.replace(/\s+/g, ' ').trim() ?? '';
  }

  /** Uploads a valid file and answers the API call with `body` (and `status`, for errors). */
  async function computeOdds(body: object | null, status = 200): Promise<void> {
    select(file('empire.json', empireJson(6)));
    await settle();
    http.expectOne('/api/odds').flush(body, { status, statusText: 'x' });
    fixture.detectChanges();
  }

  describe('upload lock', () => {
    it('locks the upload while the file is read and ignores other files', async () => {
      const a = deferredFile('a.json', empireJson(6));
      const b = deferredFile('b.json', empireJson(7));

      select(a.file);
      expect(page.busy()).toBe(true);
      expect(input().disabled).toBe(true);
      expect(fixture.nativeElement.querySelector('.spinner')).not.toBeNull();

      select(b.file);
      drop(b.file, b.file);
      await finishRead(a);

      expect(page.fileName()).toBe('a.json');
      expect(page.status()).toBe('valid');
      expect(http.expectOne('/api/odds').request.body.countdown).toBe(6);
    });

    it('stays locked until the API responds, then unlocks', async () => {
      const a = deferredFile('a.json', empireJson(6));
      const b = deferredFile('b.json', empireJson(7));

      select(a.file);
      await finishRead(a);
      const request = http.expectOne('/api/odds');
      expect(page.busy()).toBe(true);

      drop(b.file);
      expect(page.fileName()).toBe('a.json');

      request.flush({ odds: 81 });
      expect(page.busy()).toBe(false);
      expect(input().disabled).toBe(false);
      expect(fixture.nativeElement.querySelector('.spinner')).toBeNull();
    });

    it('unlocks after an API error', async () => {
      const a = deferredFile('a.json', empireJson(6));

      select(a.file);
      await finishRead(a);
      http.expectOne('/api/odds').flush(null, { status: 500, statusText: 'Server Error' });

      expect(page.apiStatus()).toBe('error');
      expect(page.busy()).toBe(false);
    });

    it('unlocks right away for an invalid file', async () => {
      const a = deferredFile('a.json', '{ not json');

      select(a.file);
      await finishRead(a);

      expect(page.status()).toBe('invalid');
      expect(page.busy()).toBe(false);
      http.expectNone('/api/odds');
    });
  });

  describe('valid file', () => {
    it('sends only the Empire fields and shows a summary', async () => {
      const hunters = [
        { planet: 'Hoth', day: 6, note: 'x' },
        { planet: 'Hoth', day: 7 },
        { planet: 'Endor', day: 8 },
      ];
      select(
        file('empire.json', JSON.stringify({ countdown: 9, extra: 1, bounty_hunters: hunters })),
      );
      await settle();

      const request = http.expectOne('/api/odds');
      expect(request.request.body).toEqual({
        countdown: 9,
        bounty_hunters: [
          { planet: 'Hoth', day: 6 },
          { planet: 'Hoth', day: 7 },
          { planet: 'Endor', day: 8 },
        ],
      });
      expect(text('.summary .file')).toBe('empire.json');
      expect(
        Array.from(fixture.nativeElement.querySelectorAll('.summary dd'), (dd: Element) =>
          dd.textContent?.trim(),
        ),
      ).toEqual(['9 days', '3 on 2 planet(s)']);
      expect(text('.status')).toContain('Computing the odds…');
      request.flush({ odds: 81 });
    });

    it.each([
      [0, 'unreachable', '0%', 'cannot reach its destination before the countdown'],
      [100, 'safe', '100%', 'without meeting any bounty hunters'],
      [81, 'risky', '81%', 'bounty hunters may capture it'],
      [65.61, 'risky', '65.61%', 'bounty hunters may capture it'],
    ])('shows odds of %s as %s', async (odds, band, shown, sentence) => {
      await computeOdds({ odds });

      expect(fixture.nativeElement.querySelector('.result').classList).toContain(band);
      expect(text('.result-odds')).toBe(shown);
      expect(text('.result')).toContain(sentence);
    });

    it.each([0.004498, 5e-324])('never shows reachable odds of %s as 0%%', async (odds) => {
      await computeOdds({ odds });

      expect(text('.result-odds')).toBe('< 0.01%');
      expect(fixture.nativeElement.querySelector('.result').classList).toContain('risky');
    });

    it('shows the API error with the server messages', async () => {
      await computeOdds({ errors: { 'bounty_hunters[0].day': 'must be an integer' } }, 400);

      expect(text('.errors p')).toBe(
        'The odds could not be computed. The request was invalid. (HTTP 400)',
      );
      expect(text('.errors li')).toBe('bounty_hunters[0].day: must be an integer');
    });

    it('cancels the pending request when the page is destroyed', async () => {
      select(file('empire.json', empireJson(6)));
      await settle();
      const request = http.expectOne('/api/odds');

      fixture.destroy();

      expect(request.cancelled).toBe(true);
    });
  });

  describe('invalid file', () => {
    it('lists the validation errors with their field path', async () => {
      select(file('empire.json', empireJson(-1, [{ planet: '', day: 1 }])));
      await settle();

      expect(text('.errors p')).toBe('empire.json is not a valid Empire file:');
      expect(
        Array.from(fixture.nativeElement.querySelectorAll('.errors li'), (li: Element) =>
          li.textContent?.trim(),
        ),
      ).toEqual(['countdown: must be at least 0', 'bounty_hunters[0].planet: must not be empty']);
      http.expectNone('/api/odds');
    });

    it('shows the first 50 errors and counts the rest', async () => {
      const hunters = Array.from({ length: 60 }, () => ({ planet: 'Hoth', day: -1 }));
      select(file('empire.json', empireJson(6, hunters)));
      await settle();
      fixture.detectChanges();

      expect(fixture.nativeElement.querySelectorAll('.errors li').length).toBe(50);
      expect(text('.errors')).toContain('and 10 more');
    });

    it('rejects a file without the .json extension without reading it', async () => {
      const read = vi.fn(async () => empireJson(6));
      select(file('empire.txt', empireJson(6), { text: read }));
      await settle();

      expect(page.errors()).toEqual([{ path: '', message: 'must be a .json file' }]);
      expect(read).not.toHaveBeenCalled();
    });

    it('rejects a file over the size limit without reading it', async () => {
      const read = vi.fn(async () => empireJson(6));
      select(file('empire.json', '', { size: MAX_FILE_SIZE + 1, text: read }));
      await settle();

      expect(page.errors()[0].message).toMatch(/^must be at most 2 MB \(this file is 2\.0 MB\)$/);
      expect(read).not.toHaveBeenCalled();
      expect(page.busy()).toBe(false);
    });

    it('reports a file that cannot be read', async () => {
      select(file('empire.json', '', { text: () => Promise.reject(new Error('locked')) }));
      await settle();

      expect(page.errors()).toEqual([{ path: '', message: 'could not read the file' }]);
    });

    it('rejects a drop of several files', () => {
      drop(file('a.json', empireJson(6)), file('b.json', empireJson(7)));

      expect(text('.errors')).toBe('The file could not be used: drop a single file');
      http.expectNone('/api/odds');
    });
  });

  describe('drag and drop', () => {
    function dragEvent(type: string, relatedTarget: EventTarget | null = null): DragEvent {
      const event = new Event(type, { bubbles: true, cancelable: true }) as DragEvent;
      Object.defineProperty(event, 'dataTransfer', { value: { dropEffect: 'copy', files: [] } });
      Object.defineProperty(event, 'relatedTarget', { value: relatedTarget });
      return event;
    }

    beforeEach(() => {
      // The page listens on `document`, so it must be attached to it.
      document.body.appendChild(fixture.nativeElement);
      fixture.detectChanges();
    });

    afterEach(() => fixture.nativeElement.remove());

    const zone = (): HTMLElement => fixture.nativeElement.querySelector('.drop-zone');

    it('highlights the drop zone while a file is dragged over it', () => {
      const event = dragEvent('dragover');
      zone().dispatchEvent(event);
      fixture.detectChanges();

      expect(event.defaultPrevented).toBe(true);
      expect(event.dataTransfer?.dropEffect).toBe('copy');
      expect(zone().classList).toContain('dragging');
    });

    it('keeps the highlight when moving onto a child of the drop zone', () => {
      zone().dispatchEvent(dragEvent('dragover'));
      zone().dispatchEvent(dragEvent('dragleave', zone().querySelector('.drop-title')));
      fixture.detectChanges();
      expect(zone().classList).toContain('dragging');

      zone().dispatchEvent(dragEvent('dragleave', fixture.nativeElement.querySelector('h1')));
      fixture.detectChanges();
      expect(zone().classList).not.toContain('dragging');
    });

    it('blocks drops outside the drop zone', () => {
      const outside = fixture.nativeElement.querySelector('h1') as HTMLElement;
      const dragover = dragEvent('dragover');
      const dropEvent = dragEvent('drop');

      outside.dispatchEvent(dragover);
      outside.dispatchEvent(dropEvent);

      expect(dragover.defaultPrevented).toBe(true);
      expect(dragover.dataTransfer?.dropEffect).toBe('none');
      expect(dropEvent.defaultPrevented).toBe(true);
      expect(page.status()).toBe('idle');
    });
  });

  it('resets the file input so the same file can be chosen again', async () => {
    const target = {
      files: [file('empire.json', '{ not json')],
      value: 'C:\\fakepath\\empire.json',
    };

    page.onFileSelected({ target });
    await settle();

    expect(target.value).toBe('');
  });
});
