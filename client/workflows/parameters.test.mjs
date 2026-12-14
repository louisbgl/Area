import assert from 'node:assert/strict';
import { test } from 'node:test';
import { insertReference, parameterDefaults, parameterFields } from './parameters.ts';

function node(params) {
  return { id: 'demo.send', name: 'Send', description: '', outputs: [], params };
}

test('catalogue schemas drive required fields, nullable enums and scalar defaults', () => {
  const definition = node({
    $defs: { Priority: { type: 'string', enum: ['low', 'high'] } },
    required: ['message'],
    properties: {
      message: { type: 'string', title: 'Message', description: 'Notification body' },
      priority: { anyOf: [{ $ref: '#/$defs/Priority' }, { type: 'null' }], default: null },
      retries: { type: 'integer', default: 0 },
      enabled: { type: 'boolean', default: false },
      title: { type: 'string', default: '' },
    },
  });
  const fields = parameterFields(definition);
  assert.deepEqual(fields[0], {
    name: 'message', label: 'Message', description: 'Notification body', required: true,
    type: 'string', choices: undefined, defaultValue: undefined,
  });
  assert.equal(fields[1].type, 'string');
  assert.deepEqual(fields[1].choices, ['low', 'high']);
  assert.equal(fields[1].required, false);
  assert.deepEqual(parameterDefaults(definition), { retries: 0, enabled: false, title: '' });
});

test('local references decode JSON pointer escapes and preserve field titles', () => {
  const fields = parameterFields(node({
    $defs: { 'a/b~c': { type: 'number', title: 'Definition' } },
    properties: { amount: { $ref: '#/$defs/a~1b~0c', title: 'Amount' } },
  }));
  assert.equal(fields[0].type, 'number');
  assert.equal(fields[0].label, 'Amount');
});

test('unknown or recursive schemas are unsupported without crashing or inventing defaults', () => {
  const definition = node({
    $defs: { Loop: { $ref: '#/$defs/Loop' } },
    properties: {
      recursive: { $ref: '#/$defs/Loop' },
      object: { type: 'object', default: {} },
      array: { type: 'array', default: [] },
    },
  });
  assert.ok(parameterFields(definition).every(field => field.type === 'unsupported'));
  assert.deepEqual(parameterDefaults(definition), {});
  assert.deepEqual(parameterFields(node({})), []);
});

test('enum values retain their primitive type and consts become choices', () => {
  const fields = parameterFields(node({ properties: {
    count: { type: 'integer', enum: [0, 1, null] },
    flag: { const: false },
  } }));
  assert.deepEqual(fields[0].choices, [0, 1]);
  assert.deepEqual(fields[1].choices, [false]);
  assert.equal(fields[1].type, 'boolean');
});

test('data insertion appends, replaces selected text and starts numeric or empty values', () => {
  const reference = '{{ trigger.title }}';
  assert.equal(insertReference('Hello ', reference), `Hello ${reference}`);
  assert.equal(insertReference('Hello world!', reference, 6, 11), `Hello ${reference}!`);
  assert.equal(insertReference(undefined, reference), reference);
  assert.equal(insertReference(3, reference), reference);
  assert.equal(insertReference('abc', reference, -1, 100), reference);
});
