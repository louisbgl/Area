import assert from 'node:assert/strict';
import { test } from 'node:test';
import createClient from 'openapi-fetch';
import { completeConnection, disconnectService, loadServices, startConnection } from './api.ts';

function client(handler) {
  return createClient({
    baseUrl: 'https://area.example',
    headers: { Authorization: 'Bearer session' },
    fetch: async request => {
      assert.equal(request.headers.get('Authorization'), 'Bearer session');
      return handler(request);
    },
  });
}

test('loads the full catalogue, including services without accounts, and user connections', async () => {
  const services = [{ id: 'github', auth: 'oauth2' }, { id: 'ntfy', auth: 'none' }];
  const connections = [{ service: 'github', account: 'mathys' }];
  const api = client(request => Response.json(new URL(request.url).pathname === '/about.json'
    ? { services } : connections));
  assert.deepEqual(await loadServices(api, new AbortController().signal), { services, connections });
});

test('OAuth start uses the exact return address and complete sends state/code with the session', async () => {
  const connection = { service: 'github', account: 'mathys' };
  const api = client(async request => {
    assert.equal(request.method, 'POST');
    if (new URL(request.url).pathname === '/connections/github/start') {
      assert.deepEqual(await request.json(), { redirect_uri: 'https://web.example/connections' });
      return Response.json({ authorize_url: 'https://github.com/login/oauth/authorize?state=random' });
    }
    assert.equal(new URL(request.url).pathname, '/connections/github/complete');
    assert.deepEqual(await request.json(), { state: 'random', code: 'one-use-code' });
    return Response.json(connection);
  });
  assert.equal(await startConnection(api, 'github', 'https://web.example/connections'),
    'https://github.com/login/oauth/authorize?state=random');
  assert.deepEqual(await completeConnection(api, 'github', 'random', 'one-use-code'), connection);
});

test('provider and configuration failures propagate for translated feedback', async () => {
  for (const [status, code] of [[503, 'service_unavailable'], [502, 'provider_error'], [400, 'invalid_state']]) {
    const api = client(() => Response.json({ code }, { status }));
    await assert.rejects(startConnection(api, 'github', 'https://web.example/connections'), { code });
    await assert.rejects(completeConnection(api, 'github', 'state', 'code'), { code });
  }
});


test('disconnect sends authenticated DELETE, accepts an empty 204 and propagates errors', async () => {
  const api = client(request => {
    assert.equal(request.method, 'DELETE');
    assert.equal(new URL(request.url).pathname, '/connections/github');
    return new Response(null, { status: 204 });
  });
  await disconnectService(api, 'github');
  const failed = client(() => Response.json({ code: 'not_found' }, { status: 404 }));
  await assert.rejects(disconnectService(failed, 'github'), { code: 'not_found' });
});
