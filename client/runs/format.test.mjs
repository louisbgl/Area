import assert from 'node:assert/strict';
import { test } from 'node:test';
import { formatDateTime, formatDuration } from './format.ts';

test('a duration is in ms, then seconds, then minutes', () => {
  const start = '2026-12-14T10:00:00.000Z';
  assert.equal(formatDuration(start, '2026-12-14T10:00:00.850Z'), '850 ms');
  assert.equal(formatDuration(start, '2026-12-14T10:00:04.200Z'), '4.2 s');
  assert.equal(formatDuration(start, '2026-12-14T10:01:05.000Z'), '1 min 5 s');
});

test('no duration until the run has started and finished', () => {
  assert.equal(formatDuration(null, null), null);
  assert.equal(formatDuration('2026-12-14T10:00:00Z', null), null);
});

test('a clock going backwards never gives a negative duration', () => {
  assert.equal(formatDuration('2026-12-14T10:00:01Z', '2026-12-14T10:00:00Z'), '0 ms');
});

test('dates follow the language', () => {
  const iso = '2026-12-14T10:00:00Z';
  assert.notEqual(formatDateTime(iso, 'fr'), formatDateTime(iso, 'en'));
  assert.match(formatDateTime(iso, 'en'), /2026/);
});
