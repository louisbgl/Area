// No React Native import here: `node --test` runs this file as is (auth/session.test.mjs).

export type TokenPair = { access_token: string; refresh_token?: string | null };

/** Where the refresh token waits between launches. The access token only lives in memory. */
export type RefreshStore = {
  /** `cookie` (web): the server keeps it in an httpOnly cookie, out of reach of scripts.
   * `body` (mobile): we keep it in the device's secure storage. */
  delivery: 'body' | 'cookie';
  load(): Promise<string | null>;
  save(token: string | null): Promise<void>;
};

/** An API answer that wasn't 2xx, with the problem's `code` (docs/API.md). */
export class ApiProblem extends Error {
  // Plain fields, not `constructor(readonly ...)`: node's type stripping can't run those
  readonly status: number;
  readonly code: string;

  constructor(status: number, code: string) {
    super(code);
    this.status = status;
    this.code = code;
  }
}

export async function toProblem(response: Response): Promise<ApiProblem> {
  const body = await response.json().catch(() => null);
  const code = typeof body?.code === 'string' ? body.code : 'unknown';
  return new ApiProblem(response.status, code);
}

/** The server says `unauthenticated` when the access token expired: refreshing fixes it.
 * `invalid_token` means the refresh token is dead: only a new login fixes it. */
async function accessExpired(response: Response): Promise<boolean> {
  if (response.status !== 401) return false;
  return (await toProblem(response.clone())).code === 'unauthenticated';
}

/** React Native's fetch never gives up on its own: a firewall that drops packets
 * would leave a spinner for minutes. */
const TIMEOUT_MS = 15_000;

export function createSession(
  store: RefreshStore,
  serverAddress: () => Promise<string>,
  baseFetch: typeof fetch = (...args) => fetch(...args),
  timeoutMs = TIMEOUT_MS,
) {
  let accessToken: string | null = null;
  let refreshing: Promise<boolean> | null = null;
  const signedOutListeners = new Set<() => void>();

  async function send(request: Request): Promise<Response> {
    const timeout = new AbortController();
    const timer = setTimeout(() => timeout.abort(), timeoutMs);
    // `include`: the browser sends the refresh cookie (path /auth) across ports
    const authorized = new Request(request, { credentials: 'include', signal: timeout.signal });
    if (accessToken) authorized.headers.set('Authorization', `Bearer ${accessToken}`);
    try {
      return await baseFetch(authorized);
    } catch (error) {
      // A TypeError, like any unreachable server: the app shows `network_error`
      if (timeout.signal.aborted) throw new TypeError('The server did not answer in time');
      throw error;
    } finally {
      clearTimeout(timer);
    }
  }

  async function post(path: string, body?: object): Promise<Response> {
    return send(new Request(new URL(path, await serverAddress()), {
      method: 'POST',
      headers: body ? { 'Content-Type': 'application/json' } : {},
      body: body ? JSON.stringify(body) : undefined,
    }));
  }

  async function accept(pair: TokenPair) {
    accessToken = pair.access_token;
    if (store.delivery === 'body') await store.save(pair.refresh_token ?? null);
  }

  /** Forget the tokens on this device and tell the app. The server is not called. */
  async function forget() {
    accessToken = null;
    await store.save(null);
    signedOutListeners.forEach((listener) => listener());
  }

  async function requestRefresh(): Promise<boolean> {
    const token = await store.load();
    if (store.delivery === 'body' && !token) return false;
    // Web: empty body, the cookie carries the token
    const response = await post('/auth/refresh', token ? { refresh_token: token } : {});
    if (response.ok) {
      await accept(await response.json());
      return true;
    }
    if (response.status === 401) await forget();
    return false;
  }

  /** One refresh at a time. Refresh tokens are single use: two parallel refreshes
   * would send the same token twice, and the second would log the user out. */
  function refresh(): Promise<boolean> {
    refreshing ??= requestRefresh().finally(() => { refreshing = null; });
    return refreshing;
  }

  return {
    refresh,
    forget,

    async login(email: string, password: string) {
      const response = await post('/auth/login', { email, password, token_delivery: store.delivery });
      if (!response.ok) throw await toProblem(response);
      await accept(await response.json());
    },

    async logout() {
      try {
        const response = await post('/auth/logout');
        if (await accessExpired(response) && await refresh()) await post('/auth/logout');
      } catch {
        // Best effort: clear local tokens even when the server can't be reached.
      } finally {
        await forget();
      }
    },

    /** `fetch` for the API client: adds the access token, refreshes it once when it expired. */
    async fetch(request: Request): Promise<Response> {
      const retry = request.clone();
      const response = await send(request);
      if (!(await accessExpired(response)) || !(await refresh())) return response;
      return send(retry);
    },

    onSignedOut(listener: () => void) {
      signedOutListeners.add(listener);
      return () => { signedOutListeners.delete(listener); };
    },
  };
}

export type Session = ReturnType<typeof createSession>;
