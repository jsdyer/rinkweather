import test from 'node:test';
import assert from 'node:assert/strict';
import { stats, split, dates, norm, matchingDays } from '../web/model.mjs';
test('calendar, names and gaps', () => {
  assert.equal(dates('2023').length, 182);
  assert.equal(dates('2024').length, 181);
  assert.equal(norm('Été–Jarry'), 'ete jarry');
  assert.deepEqual(stats('.OmUO.c'), {
    days: 3,
    known: 4,
    mixed: 1,
    first: 1,
    last: 4,
    longest: 2,
    blank: 1,
  });
  assert.equal(stats('...').first, null);
});
test('count paired dates once and keep equality in lower bin', () => {
  assert.deepEqual(
    split(
      'oMCU.O',
      [-1, 0, 1, 1, 2, null].map((t) => [0, 0, t]),
      0,
    ),
    [
      { yes: 2, n: 2 },
      { yes: 0, n: 1 },
    ],
  );
});

test('rink comparison counts mixed as open and excludes unknown days', () => {
  const series = ['OoMCU.o', 'Cm.mOOu'];
  assert.deepEqual(matchingDays(series, 'open'), [0, 1, 2, 6]);
  assert.deepEqual(matchingDays(series, 'both'), [1]);
  assert.deepEqual(matchingDays(series, 'split'), [0, 3]);
  assert.deepEqual(matchingDays(series.slice(0, 1), 'split'), []);
});
