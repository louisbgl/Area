import assert from 'node:assert/strict';
import { test } from 'node:test';
import { nodeKinds } from './nodes.ts';

const send = (id) => ({ id, type: 'ntfy.send', params: {} });

test('the trigger, steps, the condition and both branches are found', () => {
  const kinds = nodeKinds({
    trigger: { type: 'ntfy.message_received', params: {} },
    steps: [send('step_1')],
    condition: { id: 'condition_1', then: [send('step_2')], else: [send('step_3')] },
  });
  assert.deepEqual(kinds.get('trigger'), { role: 'trigger', type: 'ntfy.message_received' });
  assert.deepEqual(kinds.get('step_1'), { role: 'reaction', type: 'ntfy.send' });
  assert.deepEqual(kinds.get('step_3'), { role: 'reaction', type: 'ntfy.send' });
  assert.deepEqual(kinds.get('condition_1'), { role: 'condition' });
});

test('a node deleted since the run, or no workflow, is unknown', () => {
  assert.equal(nodeKinds({ trigger: { type: 'ntfy.message_received', params: {} }, steps: [], condition: null }).get('step_9'), undefined);
  assert.equal(nodeKinds(null).size, 0);
});
