import { MAX_BOUNTY_HUNTERS, MAX_COUNTDOWN, ParseResult, parseEmpire } from './empire.model';

/** Parses an object literal written as JSON. */
function parse(data: unknown): ParseResult {
  return parseEmpire(JSON.stringify(data));
}

/** The errors of a result that must be invalid. */
function errorsOf(result: ParseResult) {
  if (result.ok) {
    throw new Error('expected an invalid file');
  }
  return result.errors;
}

const hunter = { planet: 'Hoth', day: 6 };

describe('parseEmpire', () => {
  describe('valid files', () => {
    it('returns the Empire data', () => {
      const result = parse({
        countdown: 7,
        bounty_hunters: [hunter, { planet: 'Endor', day: 0 }],
      });

      expect(result).toEqual({
        ok: true,
        empire: {
          countdown: 7,
          bounty_hunters: [hunter, { planet: 'Endor', day: 0 }],
        },
      });
    });

    it('drops unknown keys, at the top level and in hunters', () => {
      const result = parse({
        countdown: 7,
        extra: true,
        bounty_hunters: [{ ...hunter, note: 'x' }],
      });

      expect(result).toEqual({ ok: true, empire: { countdown: 7, bounty_hunters: [hunter] } });
    });

    it('accepts the limits', () => {
      const hunters = Array.from({ length: MAX_BOUNTY_HUNTERS }, () => hunter);

      expect(parse({ countdown: 0, bounty_hunters: [] }).ok).toBe(true);
      expect(parse({ countdown: MAX_COUNTDOWN, bounty_hunters: hunters }).ok).toBe(true);
    });

    it('accepts any safe integer day, also after the countdown', () => {
      const day = Number.MAX_SAFE_INTEGER;

      expect(parse({ countdown: 7, bounty_hunters: [{ planet: 'Hoth', day }] }).ok).toBe(true);
    });

    it('reads 6.0 as the integer 6', () => {
      const result = parseEmpire('{"countdown": 6.0, "bounty_hunters": []}');

      expect(result).toEqual({ ok: true, empire: { countdown: 6, bounty_hunters: [] } });
    });
  });

  describe('the whole file', () => {
    it.each([
      ['not JSON', '{ not json', 'invalid JSON'],
      ['empty', '', 'invalid JSON'],
      ['a list', '[]', 'must be a JSON object'],
      ['null', 'null', 'must be a JSON object'],
      ['a number', '7', 'must be a JSON object'],
    ])('rejects a file that is %s', (_, text, message) => {
      expect(errorsOf(parseEmpire(text))).toEqual([{ path: '', message }]);
    });
  });

  describe('countdown', () => {
    it.each([
      ['missing', undefined, 'is required'],
      ['a string', '7', 'must be an integer'],
      ['a boolean', true, 'must be an integer'],
      ['a float', 6.5, 'must be an integer'],
      ['null', null, 'must be an integer'],
      ['negative', -1, 'must be at least 0'],
      ['over the limit', MAX_COUNTDOWN + 1, `must be at most ${MAX_COUNTDOWN}`],
    ])('rejects a countdown that is %s', (_, countdown, message) => {
      expect(errorsOf(parse({ countdown, bounty_hunters: [] }))).toEqual([
        { path: 'countdown', message },
      ]);
    });
  });

  describe('bounty_hunters', () => {
    it.each([
      ['missing', undefined, 'is required'],
      ['an object', {}, 'must be a list'],
      ['a string', 'Hoth', 'must be a list'],
      [
        'over the limit',
        Array.from({ length: MAX_BOUNTY_HUNTERS + 1 }, () => hunter),
        `must have at most ${MAX_BOUNTY_HUNTERS} entries`,
      ],
    ])('rejects a list that is %s', (_, bounty_hunters, message) => {
      expect(errorsOf(parse({ countdown: 7, bounty_hunters }))).toEqual([
        { path: 'bounty_hunters', message },
      ]);
    });

    it.each([
      ['a string', 'Hoth'],
      ['a list', [hunter]],
      ['null', null],
    ])('rejects a hunter that is %s', (_, value) => {
      expect(errorsOf(parse({ countdown: 7, bounty_hunters: [hunter, value] }))).toEqual([
        { path: 'bounty_hunters[1]', message: 'must be an object' },
      ]);
    });

    it.each([
      ['missing', { day: 6 }, 'is required'],
      ['a number', { planet: 3, day: 6 }, 'must be a string'],
      ['empty', { planet: '', day: 6 }, 'must not be empty'],
      ['blank', { planet: '   ', day: 6 }, 'must not be empty'],
    ])('rejects a planet that is %s', (_, value, message) => {
      expect(errorsOf(parse({ countdown: 7, bounty_hunters: [value] }))).toEqual([
        { path: 'bounty_hunters[0].planet', message },
      ]);
    });

    it.each([
      ['missing', undefined, 'is required'],
      ['a boolean', false, 'must be an integer'],
      ['a float', 1.5, 'must be an integer'],
      ['negative', -1, 'must be at least 0'],
      ['an unsafe integer', 2 ** 53 + 2, `must be at most ${Number.MAX_SAFE_INTEGER}`],
      ['1e21', 1e21, `must be at most ${Number.MAX_SAFE_INTEGER}`],
    ])('rejects a day that is %s', (_, day, message) => {
      expect(errorsOf(parse({ countdown: 7, bounty_hunters: [{ planet: 'Hoth', day }] }))).toEqual([
        { path: 'bounty_hunters[0].day', message },
      ]);
    });
  });

  it('reports every problem at once, in file order', () => {
    const result = parse({
      countdown: -1,
      bounty_hunters: [hunter, { planet: '', day: 'x' }, 'Endor'],
    });

    expect(errorsOf(result)).toEqual([
      { path: 'countdown', message: 'must be at least 0' },
      { path: 'bounty_hunters[1].planet', message: 'must not be empty' },
      { path: 'bounty_hunters[1].day', message: 'must be an integer' },
      { path: 'bounty_hunters[2]', message: 'must be an object' },
    ]);
  });
});
