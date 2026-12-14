import { useCallback, useEffect, useState } from 'react';
import { getApi } from './client';
import { getErrorCode } from './errors';

export type Api = Awaited<ReturnType<typeof getApi>>;

/**
 * Loads a page's data once, and again on `reload`. `load` must be stable (`useCallback`):
 * a new function loads again. A page left before the answer ignores it.
 */
export function useLoad<T>(load: (api: Api, signal: AbortSignal) => Promise<T>) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [revision, setRevision] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    const live = () => !controller.signal.aborted;
    getApi()
      .then((api) => load(api, controller.signal))
      .then(
        (result) => { if (live()) { setData(result); setError(null); } },
        (failure: unknown) => { if (live()) setError(getErrorCode(failure)); },
      )
      .finally(() => { if (live()) setLoading(false); });
    return () => controller.abort();
  }, [load, revision]);

  const reload = useCallback(() => {
    setLoading(true);
    setError(null);
    setRevision((value) => value + 1);
  }, []);

  return { data, setData, error, loading, reload };
}
