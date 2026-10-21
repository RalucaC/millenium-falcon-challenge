import { Component, DestroyRef, computed, inject, signal } from '@angular/core';
import { Subscription } from 'rxjs';
import {
  Empire,
  MAX_BOUNTY_HUNTERS,
  MAX_COUNTDOWN,
  MAX_FILE_SIZE,
  MAX_FILE_SIZE_MB,
  ValidationError,
  parseEmpire,
} from './empire.model';
import { ApiError, toApiError } from '../core/api-error';
import { OddsResponse, OddsService } from './odds.service';

type UploadStatus = 'idle' | 'reading' | 'valid' | 'invalid';
type ApiStatus = 'idle' | 'loading' | 'done' | 'error';

/** The three outcomes of the challenge: unreachable, reachable with a risk of capture, safe. */
type OddsBand = 'unreachable' | 'risky' | 'safe';

/** Number of validation errors listed before collapsing the rest into "and N more". */
const MAX_ERRORS_SHOWN = 50;

@Component({
  selector: 'app-odds-page',
  styleUrl: './odds-page.css',
  templateUrl: './odds-page.html',
  host: {
    '(document:dragover)': 'onDocumentDragOver($event)',
    '(document:drop)': 'onDocumentDrop($event)',
  },
})
export class OddsPageComponent {
  private readonly oddsService = inject(OddsService);

  protected readonly maxCountdown = MAX_COUNTDOWN;
  protected readonly maxBountyHunters = MAX_BOUNTY_HUNTERS;
  protected readonly maxFileSizeMb = MAX_FILE_SIZE_MB;

  protected readonly status = signal<UploadStatus>('idle');
  protected readonly fileName = signal<string | null>(null);
  protected readonly empire = signal<Empire | null>(null);
  protected readonly errors = signal<ValidationError[]>([]);
  protected readonly dragging = signal(false);

  protected readonly apiStatus = signal<ApiStatus>('idle');
  protected readonly response = signal<OddsResponse | null>(null);
  protected readonly apiError = signal<ApiError | null>(null);

  protected readonly shownErrors = computed(() => this.errors().slice(0, MAX_ERRORS_SHOWN));
  protected readonly hiddenErrorCount = computed(() =>
    Math.max(0, this.errors().length - MAX_ERRORS_SHOWN),
  );
  protected readonly oddsBand = computed<OddsBand | null>(() => {
    const odds = this.response()?.odds;
    if (odds === undefined) {
      return null;
    }
    return odds === 0 ? 'unreachable' : odds === 100 ? 'safe' : 'risky';
  });
  /** Shown as is (already rounded by the backend); a reachable destination never reads as 0%. */
  protected readonly oddsText = computed(() => {
    const odds = this.response()?.odds;
    if (odds === undefined) {
      return '';
    }
    return odds > 0 && odds < 0.01 ? '< 0.01%' : `${odds}%`;
  });
  protected readonly planetCount = computed(
    () => new Set(this.empire()?.bounty_hunters.map((h) => h.planet)).size,
  );
  /** A file is being read or its odds computed: the upload is locked until it is done. */
  protected readonly busy = computed(
    () => this.status() === 'reading' || this.apiStatus() === 'loading',
  );

  /** The pending POST /api/odds, cancelled when a new file is chosen or the page is destroyed. */
  private request: Subscription | null = null;
  /** Identifies the latest load; a read that finishes after a newer file or error is ignored. */
  private loadId = 0;

  constructor() {
    inject(DestroyRef).onDestroy(() => this.request?.unsubscribe());
  }

  protected onFileSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0];
    if (file && !this.busy()) {
      void this.load(file);
    }
    // Reset so that choosing the same file again still triggers a change event.
    input.value = '';
  }

  protected onDragOver(event: DragEvent): void {
    // Always prevent the default, otherwise the browser would open the dropped file.
    event.preventDefault();
    if (this.busy()) {
      if (event.dataTransfer) {
        event.dataTransfer.dropEffect = 'none';
      }
      return;
    }
    this.dragging.set(true);
  }

  protected onDragLeave(event: DragEvent): void {
    // Moving onto a child of the drop zone also fires `dragleave`: only a real exit counts.
    const zone = event.currentTarget as HTMLElement;
    if (event.relatedTarget instanceof Node && zone.contains(event.relatedTarget)) {
      return;
    }
    this.dragging.set(false);
  }

  protected onDrop(event: DragEvent): void {
    event.preventDefault();
    this.dragging.set(false);
    const files = event.dataTransfer?.files;
    if (this.busy() || !files) {
      return;
    }
    if (files.length > 1) {
      this.fail(null, [{ path: '', message: 'drop a single file' }]);
      return;
    }
    const file = files.item(0);
    if (file) {
      void this.load(file);
    }
  }

  /**
   * A file dropped outside the drop zone would make the browser open it and leave the app.
   * Events from the drop zone arrive here already handled (`defaultPrevented`); any other
   * drag over the page shows the "not allowed" cursor and its drop is ignored.
   */
  protected onDocumentDragOver(event: DragEvent): void {
    if (event.defaultPrevented) {
      return;
    }
    event.preventDefault();
    if (event.dataTransfer) {
      event.dataTransfer.dropEffect = 'none';
    }
  }

  protected onDocumentDrop(event: DragEvent): void {
    event.preventDefault();
  }

  protected formatError(error: ValidationError): string {
    return error.path ? `${error.path}: ${error.message}` : error.message;
  }

  private async load(file: File): Promise<void> {
    const loadId = ++this.loadId;
    this.fileName.set(file.name);
    this.empire.set(null);
    this.errors.set([]);
    this.resetApi();

    if (!file.name.toLowerCase().endsWith('.json')) {
      this.fail(file.name, [{ path: '', message: 'must be a .json file' }]);
      return;
    }
    if (file.size > MAX_FILE_SIZE) {
      const sizeMb = (file.size / 1024 / 1024).toFixed(1);
      this.fail(file.name, [
        { path: '', message: `must be at most ${MAX_FILE_SIZE_MB} MB (this file is ${sizeMb} MB)` },
      ]);
      return;
    }

    this.status.set('reading');
    let text: string;
    try {
      text = await file.text();
    } catch {
      if (loadId === this.loadId) {
        this.fail(file.name, [{ path: '', message: 'could not read the file' }]);
      }
      return;
    }
    if (loadId !== this.loadId) {
      return;
    }

    const result = parseEmpire(text);
    if (result.ok) {
      this.empire.set(result.empire);
      this.status.set('valid');
      this.submit(result.empire);
    } else {
      this.fail(file.name, result.errors);
    }
  }

  /** Sends a valid file to the backend right away (single-purpose page, plan F3). */
  private submit(empire: Empire): void {
    this.request?.unsubscribe();
    this.apiStatus.set('loading');

    this.request = this.oddsService.computeOdds(empire).subscribe({
      next: (response) => {
        this.response.set(response);
        this.apiStatus.set('done');
      },
      error: (error: unknown) => {
        this.apiError.set(toApiError(error));
        this.apiStatus.set('error');
      },
    });
  }

  private resetApi(): void {
    // Cancelling the previous request means its response can never overwrite a newer file's.
    this.request?.unsubscribe();
    this.request = null;
    this.apiStatus.set('idle');
    this.response.set(null);
    this.apiError.set(null);
  }

  private fail(fileName: string | null, errors: ValidationError[]): void {
    // An error (e.g. a multi-file drop) replaces any read still in progress.
    this.loadId++;
    this.fileName.set(fileName);
    this.empire.set(null);
    this.errors.set(errors);
    this.status.set('invalid');
    this.resetApi();
  }
}
