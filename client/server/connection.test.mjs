import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { once } from 'node:events';
import { after, before, test } from 'node:test';
import { checkServerAddress, normalizeServerAddress } from './connection.ts';

let server;
let address;
let lastPath;

before(async () => {
  server = createServer((request, response) => {
    lastPath = request.url;
    if (request.url === '/offline/openapi.json') {
      response.writeHead(503).end();
    } else if (request.url === '/other/openapi.json') {
      response.setHeader('Content-Type', 'application/json');
      response.end(JSON.stringify({ message: 'not an API' }));
    } else if (request.url === '/bad-paths/openapi.json') {
      response.end(JSON.stringify({ openapi: '3.1.0', paths: [] }));
    } else if (request.url === '/bad-version/openapi.json') {
      response.end(JSON.stringify({ openapi: 'not-openapi', paths: {} }));
    } else if (request.url === '/html/openapi.json') {
      response.end('<html>Not an API</html>');
    } else {
      response.setHeader('Content-Type', 'application/json');
      response.end(JSON.stringify({ openapi: '3.1.0', paths: {} }));
    }
  });
  server.listen(0, '127.0.0.1');
  await once(server, 'listening');
  address = `http://127.0.0.1:${server.address().port}`;
});

after(async () => {
  await new Promise((resolve) => server.close(resolve));
});

test('normalizes HTTP and HTTPS addresses while preserving a server base path', () => {
  assert.equal(normalizeServerAddress('  http://192.168.1.10:8080///  '), 'http://192.168.1.10:8080');
  assert.equal(normalizeServerAddress('https://example.com/area/'), 'https://example.com/area');
  assert.equal(normalizeServerAddress('http://[::1]:8080/'), 'http://[::1]:8080');
});

test('rejects invalid URLs, credentials, query parameters and fragments', () => {
  for (const value of ['', 'example.com', 'http://', 'ftp://example.com',
    'http://user:pass@example.com', 'https://example.com?token=secret', 'https://example.com/#fragment']) {
    assert.throws(() => normalizeServerAddress(value), `Accepted ${value}`);
  }
});

test('checks the OpenAPI endpoint, including a server base path', async () => {
  await checkServerAddress(`${address}/area`);
  assert.equal(lastPath, '/area/openapi.json');
});

test('rejects HTTP errors, unrelated JSON and non-JSON responses', async () => {
  for (const path of ['offline', 'other', 'html', 'bad-paths', 'bad-version']) {
    await assert.rejects(checkServerAddress(`${address}/${path}`));
  }
});

test('reports network errors', async (context) => {
  context.mock.method(globalThis, 'fetch', async () => { throw new TypeError('Network unavailable'); });
  await assert.rejects(checkServerAddress(address));
});

test('aborts unreachable requests after eight seconds', async (context) => {
  context.mock.timers.enable({ apis: ['setTimeout'] });
  let signal;
  context.mock.method(globalThis, 'fetch', async (_url, options) => {
    signal = options.signal;
    return new Promise((_resolve, reject) => {
      signal.addEventListener('abort', () => reject(signal.reason), { once: true });
    });
  });
  const request = checkServerAddress(address);
  const rejection = assert.rejects(request, { name: 'AbortError' });
  context.mock.timers.tick(7999);
  assert.equal(signal.aborted, false);
  context.mock.timers.tick(1);
  await rejection;
});
