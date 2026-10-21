import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { OddsPageComponent } from './odds-page';

/** A file whose read only completes when `resolve` is called, to control the order of reads. */
function deferredFile(name: string, content: string) {
  let resolve!: () => void;
  const read = new Promise<string>((r) => (resolve = () => r(content)));
  const file = { name, text: () => read } as unknown as File;
  return { file, resolve: () => resolve(), read };
}

function empireJson(countdown: number): string {
  return JSON.stringify({ countdown, bounty_hunters: [] });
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
