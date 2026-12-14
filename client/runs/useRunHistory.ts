import { useCallback, useState } from 'react';
import { getApi } from '../api/client';
import { getErrorCode } from '../api/errors';
import { unwrap } from '../api/unwrap';
import { useLoad, type Api } from '../api/useLoad';

/** A workflow's runs, newest first. `loadMore` appends the next page while there is one. */
export function useRunHistory(workflowId: string) {
  const loadFirst = useCallback((api: Api, signal: AbortSignal) => api.GET('/workflows/{workflow_id}/runs', {
    params: { path: { workflow_id: workflowId } },
    signal,
  }).then(unwrap), [workflowId]);
  const { data, setData, error, loading, reload } = useLoad(loadFirst);
  const [moreBusy, setMoreBusy] = useState(false);
  const [moreError, setMoreError] = useState<string | null>(null);

  async function loadMore() {
    const cursor = data?.next_cursor;
    if (!cursor || moreBusy) return;
    setMoreBusy(true);
    setMoreError(null);
    try {
      const api = await getApi();
      const next = unwrap(await api.GET('/workflows/{workflow_id}/runs', {
        params: { path: { workflow_id: workflowId }, query: { cursor } },
      }));
      setData((page) => page && { items: [...page.items, ...next.items], next_cursor: next.next_cursor });
    } catch (failure) {
      setMoreError(getErrorCode(failure));
    } finally {
      setMoreBusy(false);
    }
  }

  return { page: data, error, loading, reload, loadMore, moreBusy, moreError };
}
