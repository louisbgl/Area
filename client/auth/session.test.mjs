import assert from 'node:assert/strict';
import { test } from 'node:test';
import { ApiProblem, createSession } from './session.ts';

const SERVER = 'http://api.test';

function json(status, body) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

/** A fake server: `routes` maps "METHOD /path" to a handler; every request is recorded. */
function fakeServer(routes) {
  const requests = [];
  const fetch = async (request) => {
    const url = new URL(request.url);
    const body = request.method === 'POST' ? await request.clone().text() : '';
    requests.push({
      route: `${request.method} ${url.pathname}`,
      auth: request.headers.get('Authorization'),
      credentials: request.credentials,
      body: body ? JSON.parse(body) : null,
    });
    const handler = routes[`${request.method} ${url.pathname}`];
    return handler ? handler(request) : json(404, { code: 'not_found' });
  };
  return { fetch, requests };
}

function memoryStore(delivery, token = null) {
  const store = {
    delivery,
    token,
    load: async () => store.token,
    save: async (value) => { store.token = value; },
  };
  return store;
}

const tokens = (n) => json(200, { access_token: `access-${n}`, refresh_token: `refresh-${n}` });
const webTokens = (n) => json(200, { access_token: `access-${n}`, refresh_token: null });
const expired = () => json(401, { code: 'unauthenticated' });
const dead = () => json(401, { code: 'invalid_token' });

function setup(delivery, routes, token = null) {
  const server = fakeServer(routes);
  const store = memoryStore(delivery, token);
  const session = createSession(store, async () => SERVER, server.fetch);
  return { session, store, server };
}

test('mobile login keeps the refresh token in the store and the access token in memory', async () => {
  const { session, store, server } = setup('body', {
    'POST /auth/login': () => tokens(1),
    'GET /me': () => json(200, {}),
  });

  await session.login('a@b.c', 'password1234');
  await session.fetch(new Request(`${SERVER}/me`));

  assert.equal(server.requests[0].body.token_delivery, 'body');
  assert.equal(store.token, 'refresh-1');
  assert.equal(server.requests[1].auth, 'Bearer access-1');
});

test('web login asks for the cookie, sends credentials, and stores nothing', async () => {
  const { session, store, server } = setup('cookie', { 'POST /auth/login': () => webTokens(1) });

  await session.login('a@b.c', 'password1234');

  assert.equal(server.requests[0].body.token_delivery, 'cookie');
  assert.equal(server.requests[0].credentials, 'include');
  assert.equal(store.token, null);
});

test('a failed login throws the problem code', async () => {
  const { session } = setup('body', {
    'POST /auth/login': () => json(403, { code: 'account_not_confirmed' }),
  });

  await assert.rejects(session.login('a@b.c', 'password1234'), new ApiProblem(403, 'account_not_confirmed'));
});

test('an expired access token is refreshed once, then the request is retried', async () => {
  let calls = 0;
  const { session, store, server } = setup('body', {
    'GET /me': (request) => (request.headers.get('Authorization') === 'Bearer access-2' ? json(200, { ok: true }) : expired()),
    'POST /auth/refresh': () => { calls += 1; return tokens(2); },
  }, 'refresh-1');

  const response = await session.fetch(new Request(`${SERVER}/me`));

  assert.equal(response.status, 200);
  assert.equal(calls, 1);
  assert.deepEqual(server.requests[1].body, { refresh_token: 'refresh-1' });
  assert.equal(store.token, 'refresh-2');
});

test('a retried request keeps its body', async () => {
  let attempt = 0;
  const { session } = setup('body', {
    'POST /workflows': async (request) => {
      attempt += 1;
      return attempt === 1 ? expired() : json(201, await request.json());
    },
    'POST /auth/refresh': () => tokens(2),
  }, 'refresh-1');

  const response = await session.fetch(new Request(`${SERVER}/workflows`, {
    method: 'POST',
    body: JSON.stringify({ name: 'mine' }),
  }));

  assert.deepEqual(await response.json(), { name: 'mine' });
});

test('parallel expired requests share one refresh', async () => {
  let calls = 0;
  const { session } = setup('body', {
    'GET /me': (request) => (request.headers.get('Authorization') === 'Bearer access-2' ? json(200, {}) : expired()),
    'POST /auth/refresh': async () => {
      calls += 1;
      await new Promise((resolve) => setTimeout(resolve, 10));
      return tokens(2);
    },
  }, 'refresh-1');

  const responses = await Promise.all([1, 2, 3].map(() => session.fetch(new Request(`${SERVER}/me`))));

  assert.deepEqual(responses.map((r) => r.status), [200, 200, 200]);
  assert.equal(calls, 1);
});

test('a dead refresh token signs the user out', async () => {
  const { session, store } = setup('body', {
    'GET /me': expired,
    'POST /auth/refresh': dead,
  }, 'refresh-1');
  let signedOut = false;
  session.onSignedOut(() => { signedOut = true; });

  const response = await session.fetch(new Request(`${SERVER}/me`));

  assert.equal(response.status, 401);
  assert.equal(store.token, null);
  assert.equal(signedOut, true);
});

test('other errors are returned as they are, without refreshing', async () => {
  const { session, server } = setup('body', { 'GET /me': () => json(403, { code: 'forbidden' }) }, 'refresh-1');

  const response = await session.fetch(new Request(`${SERVER}/me`));

  assert.equal(response.status, 403);
  assert.equal(server.requests.length, 1);
});

test('mobile without a stored token does not call refresh', async () => {
  const { session, server } = setup('body', {});

  assert.equal(await session.refresh(), false);
  assert.equal(server.requests.length, 0);
});

test('web refresh sends an empty body: the cookie carries the token', async () => {
  const { session, server } = setup('cookie', { 'POST /auth/refresh': () => webTokens(2) });

  assert.equal(await session.refresh(), true);
  assert.deepEqual(server.requests[0].body, {});
  assert.equal(server.requests[0].credentials, 'include');
});

for (const delivery of ['cookie', 'body']) {
  test(`${delivery} logout refreshes an expired access token and revokes the session`, async () => {
    let active = true;
    const { session, store, server } = setup(delivery, {
      'POST /auth/login': () => delivery === 'cookie' ? webTokens(1) : tokens(1),
      'POST /auth/logout': (request) => {
        if (request.headers.get('Authorization') !== 'Bearer access-2') return expired();
        active = false;
        return new Response(null, { status: 204 });
      },
      'POST /auth/refresh': () => active
        ? delivery === 'cookie' ? webTokens(2) : tokens(2)
        : dead(),
    });
    await session.login('a@b.c', 'password1234');

    await session.logout();

    assert.equal(active, false);
    assert.equal(store.token, null);
    assert.deepEqual(server.requests.map(request => request.route), [
      'POST /auth/login', 'POST /auth/logout', 'POST /auth/refresh', 'POST /auth/logout',
    ]);
    assert.equal(server.requests[3].auth, 'Bearer access-2');
    assert.equal(server.requests[3].credentials, 'include');
    assert.equal(await session.refresh(), false);
  });
}

test('logout clears the device even when the server is down', async () => {
  const server = fakeServer({ 'POST /auth/login': () => tokens(1) });
  const store = memoryStore('body');
  let down = false;
  const session = createSession(store, async () => SERVER, async (request) => {
    if (down) throw new TypeError('fetch failed');
    return server.fetch(request);
  });
  await session.login('a@b.c', 'password1234');
  down = true;

  await session.logout();

  assert.equal(store.token, null);
});

test('a server that never answers fails with a network error, not an endless spinner', async () => {
  const silent = (request) => new Promise((_, reject) => {
    request.signal.addEventListener('abort', () => reject(new DOMException('aborted', 'AbortError')));
  });
  const session = createSession(memoryStore('body'), async () => SERVER, silent, 20);

  await assert.rejects(session.login('a@b.c', 'password1234'), TypeError);
});
