import type { Client } from 'openapi-fetch';
import type { paths } from '../api/schema';

// Keep this independent of browser storage so the API contract can be tested.
type Api = Client<paths>;

function unwrap<T>(result: { data?: T; error?: unknown }): T {
  if (result.error !== undefined) throw result.error;
  return result.data as T;
}

export async function loadServices(api: Api, signal: AbortSignal) {
  const [catalogue, connections] = await Promise.all([
    api.GET('/about.json', { signal }),
    api.GET('/connections', { signal }),
  ]);
  return { services: unwrap(catalogue).services, connections: unwrap(connections) };
}

export async function startConnection(api: Api, service: string, redirectUri: string) {
  return unwrap(await api.POST('/connections/{service}/start', {
    params: { path: { service } }, body: { redirect_uri: redirectUri },
  })).authorize_url;
}

export async function completeConnection(api: Api, service: string, state: string, code: string) {
  return unwrap(await api.POST('/connections/{service}/complete', {
    params: { path: { service } }, body: { state, code },
  }));
}

export async function disconnectService(api: Api, service: string) {
  unwrap(await api.DELETE('/connections/{service}', { params: { path: { service } } }));
}
