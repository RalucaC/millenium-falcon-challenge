// Same limits as the backend and the CLI (odds_core MAX_COUNTDOWN / MAX_BOUNTY_HUNTERS).
export const MAX_COUNTDOWN = 100000;
export const MAX_BOUNTY_HUNTERS = 10000;

/**
 * Largest file read in the browser (frontend only). A file at the limits above, pretty-printed
 * with long planet names, is under 1 MB; anything much bigger cannot be valid and would only
 * freeze the page while it is read and parsed.
 */
export const MAX_FILE_SIZE_MB = 2;
export const MAX_FILE_SIZE = MAX_FILE_SIZE_MB * 1024 * 1024;

export interface BountyHunter {
  planet: string;
  day: number;
}

export interface Empire {
  countdown: number;
  bounty_hunters: BountyHunter[];
}

/** One problem in the file; `path` is empty when it is about the whole file. */
export interface ValidationError {
  path: string;
  message: string;
}

export type ParseResult = { ok: true; empire: Empire } | { ok: false; errors: ValidationError[] };

/**
 * Parses the text of an `empire.json` file and validates it with the backend rules.
 * All problems are reported at once, keyed by the same field paths as the API
 * (e.g. `bounty_hunters[1].day`).
 */
export function parseEmpire(text: string): ParseResult {
  let data: unknown;
  try {
    data = JSON.parse(text);
  } catch {
    return { ok: false, errors: [{ path: '', message: 'invalid JSON' }] };
  }
  if (!isObject(data)) {
    return { ok: false, errors: [{ path: '', message: 'must be a JSON object' }] };
  }

  const errors: ValidationError[] = [];
  checkInteger(data, 'countdown', 'countdown', 0, MAX_COUNTDOWN, errors);

  if (!('bounty_hunters' in data)) {
    errors.push({ path: 'bounty_hunters', message: 'is required' });
  } else if (!Array.isArray(data['bounty_hunters'])) {
    errors.push({ path: 'bounty_hunters', message: 'must be a list' });
  } else if (data['bounty_hunters'].length > MAX_BOUNTY_HUNTERS) {
    errors.push({
      path: 'bounty_hunters',
      message: `must have at most ${MAX_BOUNTY_HUNTERS} entries`,
    });
  } else {
    data['bounty_hunters'].forEach((hunter: unknown, i: number) => {
      const path = `bounty_hunters[${i}]`;
      if (!isObject(hunter)) {
        errors.push({ path, message: 'must be an object' });
        return;
      }
      if (!('planet' in hunter)) {
        errors.push({ path: `${path}.planet`, message: 'is required' });
      } else if (typeof hunter['planet'] !== 'string') {
        errors.push({ path: `${path}.planet`, message: 'must be a string' });
      } else if (hunter['planet'].trim() === '') {
        errors.push({ path: `${path}.planet`, message: 'must not be empty' });
      }
      checkInteger(hunter, 'day', `${path}.day`, 0, null, errors);
    });
  }

  if (errors.length > 0) {
    return { ok: false, errors };
  }
  const empire = data as unknown as Empire;
  return {
    ok: true,
    empire: {
      countdown: empire.countdown,
      bounty_hunters: empire.bounty_hunters.map(({ planet, day }) => ({ planet, day })),
    },
  };
}

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

/** A real JSON integer: booleans and non-integer numbers are rejected. */
function checkInteger(
  obj: Record<string, unknown>,
  key: string,
  path: string,
  min: number,
  max: number | null,
  errors: ValidationError[],
): void {
  if (!(key in obj)) {
    errors.push({ path, message: 'is required' });
    return;
  }
  const value = obj[key];
  if (typeof value !== 'number' || !Number.isInteger(value)) {
    errors.push({ path, message: 'must be an integer' });
  } else if (value < min) {
    errors.push({ path, message: `must be at least ${min}` });
  } else if (max !== null && value > max) {
    errors.push({ path, message: `must be at most ${max}` });
  } else if (!Number.isSafeInteger(value)) {
    // Beyond 2^53 the value has already lost precision, and from 1e21 it would be sent as
    // `1e+21`, which the backend reads as a float.
    errors.push({ path, message: `must be at most ${Number.MAX_SAFE_INTEGER}` });
  }
}
