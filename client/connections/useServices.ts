import { router } from 'expo-router';
import { useEffect, useRef, useState } from 'react';
import { getApi } from '../api/client';
import { getErrorCode } from '../api/errors';
import { useLoad } from '../api/useLoad';
import { getServerAddress } from '../server/address';
import { completeConnection, disconnectService, loadServices, startConnection } from './api';

const PENDING = 'area-service-connection';
const RESULT = 'area-service-connection-result';

export function useServices() {
  const list = useLoad(loadServices);
  const { reload, setData } = list;
  const [returned] = useState<{ error?: string; success?: boolean } | null>(() => {
    if (typeof window === 'undefined') return null;
    const saved = sessionStorage.getItem(RESULT);
    return saved ? JSON.parse(saved) : null;
  });
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(returned?.error ?? null);
  const [notice, setNotice] = useState<'success' | 'disconnectedSuccess' | null>(returned?.success ? 'success' : null);
  const handled = useRef(false);

  useEffect(() => {
    if (handled.current) return;
    handled.current = true;
    const url = new URL(window.location.href);
    sessionStorage.removeItem(RESULT);
    if (!['code', 'state', 'error'].some((key) => url.searchParams.has(key))) return;
    const code = url.searchParams.get('code');
    const state = url.searchParams.get('state');
    const failure = url.searchParams.get('error');
    async function finish() {
      const saved = sessionStorage.getItem(PENDING);
      sessionStorage.removeItem(PENDING);
      if (failure) throw { code: failure === 'access_denied' ? 'access_denied' : 'provider_error' };
      if (!saved) throw { code: 'invalid_state' };
      const pending = JSON.parse(saved);
      if (!code || !state || state !== pending.state || pending.server !== await getServerAddress()) {
        throw { code: 'invalid_state' };
      }
      setBusy(pending.service);
      await completeConnection(await getApi(), pending.service, state, code);
      sessionStorage.setItem(RESULT, JSON.stringify({ success: true }));
    }
    void finish()
      .catch((failure: unknown) => {
        sessionStorage.setItem(RESULT, JSON.stringify({ error: getErrorCode(failure) }));
      })
      // Replace the route, not just browser history: Expo would restore its old query.
      // The result survives the remount, and codes cannot be replayed on reload.
      .finally(() => router.replace('/connections'));
  }, []);

  async function connect(service: string) {
    setBusy(service);
    setError(null);
    setNotice(null);
    try {
      const server = await getServerAddress();
      const authorizeUrl = await startConnection(await getApi(), service, `${window.location.origin}/connections`);
      const url = new URL(authorizeUrl);
      const state = url.searchParams.get('state');
      if (!state || !['https:', 'http:'].includes(url.protocol)) throw { code: 'provider_error' };
      sessionStorage.setItem(PENDING, JSON.stringify({ service, state, server }));
      window.location.assign(authorizeUrl);
    } catch (failure) {
      setError(getErrorCode(failure));
      setBusy(null);
    }
  }

  async function disconnect(service: string) {
    setBusy(service);
    setError(null);
    setNotice(null);
    try {
      await disconnectService(await getApi(), service);
      setData((current) => current && ({
        ...current, connections: current.connections.filter((item) => item.service !== service),
      }));
      setNotice('disconnectedSuccess');
      reload();
    } catch (failure) {
      setError(getErrorCode(failure));
    } finally {
      setBusy(null);
    }
  }

  return { ...list, busy, connectionError: error, notice, connect, disconnect };
}
