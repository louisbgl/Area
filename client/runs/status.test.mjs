import assert from 'node:assert/strict';
import { test } from 'node:test';
import { statusTone } from './status.ts';

test('each status has its color', () => {
  assert.equal(statusTone('succeeded'), 'success');
  assert.equal(statusTone('failed'), 'danger');
  assert.equal(statusTone('running'), 'info');
  assert.equal(statusTone('pending'), 'neutral');
  assert.equal(statusTone('skipped'), 'neutral');
});
