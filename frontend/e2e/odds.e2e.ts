import { type Page, expect, test } from '@playwright/test';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';

/** The challenge examples; the backend's built-in universe is `fixtures/examples`. */
const EXAMPLES_DIR = join(__dirname, '../../fixtures/examples');

const examples = [1, 2, 3, 4].map((n) => {
  const dir = join(EXAMPLES_DIR, `example${n}`);
  const expected = JSON.parse(readFileSync(join(dir, 'expected.json'), 'utf8')) as {
    odds: number;
  };
  return { name: `example${n}`, empireFile: join(dir, 'empire.json'), odds: expected.odds };
});

function band(odds: number): string {
  return odds === 0 ? 'unreachable' : odds === 100 ? 'safe' : 'risky';
}

/** Collects console errors (CSP violations included) and failed page loads. */
function trackErrors(page: Page): string[] {
  const errors: string[] = [];
  page.on('console', (message) => {
    if (message.type() === 'error') {
      errors.push(message.text());
    }
  });
  page.on('pageerror', (error) => errors.push(error.message));
  return errors;
}

test.beforeAll(async ({ request }) => {
  // The frontend can be healthy before Django listens: wait until the API answers.
  await expect
    .poll(
      async () =>
        (await request.post('/api/odds', { data: { countdown: 0, bounty_hunters: [] } })).status(),
      { timeout: 60_000 },
    )
    .toBe(200);
});

for (const example of examples) {
  test(`${example.name}: shows odds of ${example.odds}%`, async ({ page }) => {
    const errors = trackErrors(page);
    await page.goto('/');

    await page.locator('input[type=file]').setInputFiles(example.empireFile);

    await expect(page.locator('.summary .file')).toHaveText('empire.json');
    await expect(page.locator('.result-odds')).toHaveText(`${example.odds}%`);
    await expect(page.locator('.result')).toHaveClass(new RegExp(band(example.odds)));
    expect(errors).toEqual([]);
  });
}

test('lists validation errors without calling the API', async ({ page }) => {
  const apiCalls: string[] = [];
  page.on('request', (request) => {
    if (request.url().includes('/api/')) {
      apiCalls.push(request.url());
    }
  });
  await page.goto('/');

  await page.locator('input[type=file]').setInputFiles({
    name: 'empire.json',
    mimeType: 'application/json',
    buffer: Buffer.from(JSON.stringify({ countdown: -1, bounty_hunters: [{ planet: '' }] })),
  });

  const errors = page.locator('.errors li');
  await expect(errors).toHaveText([
    'countdown: must be at least 0',
    'bounty_hunters[0].planet: must not be empty',
    'bounty_hunters[0].day: is required',
  ]);
  expect(apiCalls).toEqual([]);
});

test('the proxy forwards the API and its validation errors', async ({ request }) => {
  const valid = await request.post('/api/odds', {
    data: JSON.parse(readFileSync(examples[1]!.empireFile, 'utf8')),
  });
  expect(valid.status()).toBe(200);
  expect(await valid.json()).toEqual({ odds: examples[1]!.odds });

  const invalid = await request.post('/api/odds', { data: { countdown: -1, bounty_hunters: [] } });
  expect(invalid.status()).toBe(400);
  expect(await invalid.json()).toEqual({ errors: { countdown: 'must be at least 0' } });
});

test('serves the page with security headers and a health check', async ({ request }) => {
  const page = await request.get('/');
  expect(page.status()).toBe(200);
  expect(page.headers()['content-security-policy']).toContain("script-src 'self' 'sha256-");
  expect(page.headers()['x-content-type-options']).toBe('nosniff');
  expect(page.headers()['x-powered-by']).toBeUndefined();

  const health = await request.get('/healthz');
  expect(await health.json()).toEqual({ status: 'ok' });
});
