import assert from 'node:assert/strict';
import { test } from 'node:test';
import createClient from 'openapi-fetch';
import { BuilderApiError, loadBuilderData, saveWorkflow } from './api.ts';
import { createWorkflowDraft } from './model.ts';

const catalogue = { version: 1, services: [], condition_operators: ['equals'], oidc_providers: [] };
const document = {
  ...createWorkflowDraft(), name: 'Alerts', trigger: { type: 'demo.issue', params: {} },
  steps: [{ id: 'notify', type: 'demo.send', params: { message: '{{ trigger.title }}' } }],
};
const saved = { ...document, id: 'workflow-1', created_at: 'date', updated_at: 'date' };

function client(routes) {
  const requests = [];
  const api = createClient({
    baseUrl: 'https://area.example',
    headers: { Authorization: 'Bearer test-session' },
    fetch: async request => {
      requests.push(request);
      const key = `${request.method} ${new URL(request.url).pathname}`;
      assert.ok(key in routes, `Unexpected request: ${key}`);
      const { body, status = 200 } = routes[key];
      return Response.json(body, { status });
    },
  });
  return { api, requests };
}

function problem(code, errors = []) {
  return { type: 'about:blank', title: 'Failed', status: 422, code, detail: null, errors };
}

test('creation loads the catalogue and connections without requesting a saved workflow', async () => {
  const { api, requests } = client({
    'GET /about.json': { body: catalogue },
    'GET /connections': { body: [] },
  });
  assert.deepEqual(await loadBuilderData(api), { catalogue, connections: [], workflow: null });
  assert.equal(requests.length, 2);
  assert.ok(requests.every(request => request.headers.get('Authorization') === 'Bearer test-session'));
});

test('editing loads the saved workflow along with catalogue and connection status', async () => {
  const connections = [{ service: 'demo', account: 'Alice', connected_at: 'date' }];
  const { api } = client({
    'GET /about.json': { body: catalogue },
    'GET /connections': { body: connections },
    'GET /workflows/workflow-1': { body: saved },
  });
  assert.deepEqual(await loadBuilderData(api, 'workflow-1'), { catalogue, connections, workflow: saved });
});

test('creation uses POST and editing uses PUT without changing the document', async () => {
  const { api, requests } = client({
    'POST /workflows': { body: saved, status: 201 },
    'PUT /workflows/workflow-1': { body: saved },
  });
  const before = structuredClone(document);
  assert.deepEqual(await saveWorkflow(api, document), saved);
  assert.deepEqual(await saveWorkflow(api, document, 'workflow-1'), saved);
  assert.deepEqual(await requests[0].json(), before);
  assert.deepEqual(await requests[1].json(), before);
  assert.deepEqual(document, before);
});

test('422 errors preserve exact field locations and codes for the form', async () => {
  const fields = [
    { loc: 'steps.0.params.message', code: 'missing', message: 'Field required' },
    { loc: 'condition.then.0.type', code: 'service_not_connected', message: 'Connect demo' },
  ];
  const { api, requests } = client({
    'POST /workflows': { status: 422, body: problem('validation_failed', fields) },
  });
  await assert.rejects(saveWorkflow(api, document), error => {
    assert.ok(error instanceof BuilderApiError);
    assert.equal(error.code, 'validation_failed');
    assert.equal(error.status, 422);
    assert.deepEqual(error.fields, fields);
    return true;
  });
  assert.equal(requests.length, 1);
});

for (const status of [401, 404]) {
  test(`load errors (${status}) are reported instead of falling back to an empty editor`, async () => {
    const { api } = client({
      'GET /about.json': { body: catalogue },
      'GET /connections': { body: [] },
      'GET /workflows/workflow-1': { status, body: problem('not_found') },
    });
    await assert.rejects(loadBuilderData(api, 'workflow-1'), error => {
      assert.ok(error instanceof BuilderApiError);
      assert.equal(error.status, status);
      return true;
    });
  });
}

test('a failed connection request is not treated as an empty list of connected services', async () => {
  const { api } = client({
    'GET /about.json': { body: catalogue },
    'GET /connections': { status: 401, body: problem('unauthorized') },
  });
  await assert.rejects(loadBuilderData(api), { code: 'unauthorized' });
});

test('network failures and cancellation propagate without retrying saves', async () => {
  let calls = 0;
  const controller = new AbortController();
  controller.abort();
  const api = createClient({
    baseUrl: 'https://area.example',
    fetch: async request => {
      calls += 1;
      request.signal.throwIfAborted();
      throw new TypeError('Network unavailable');
    },
  });
  await assert.rejects(saveWorkflow(api, document, undefined, controller.signal), { name: 'AbortError' });
  assert.equal(calls, 1);
  await assert.rejects(saveWorkflow(api, document), { name: 'TypeError' });
  assert.equal(calls, 2);
});
