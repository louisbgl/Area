import { useCallback, useState } from 'react';
import type { components } from '../api/schema';
import { getApi } from '../api/client';
import { getErrorCode } from '../api/errors';
import { unwrap } from '../api/unwrap';
import { useLoad, type Api } from '../api/useLoad';

export type WorkflowSummary = components['schemas']['WorkflowSummary'];

const loadList = (api: Api, signal: AbortSignal) => api.GET('/workflows', { signal }).then(unwrap);

/**
 * The user's workflows. `toggle` flips the switch at once, and back if the server refuses.
 * `archive` takes the workflow off the list once the server archived it.
 */
export function useWorkflowList() {
  const { data, setData, error, loading, reload } = useLoad(loadList);
  const [busy, setBusy] = useState<string[]>([]);
  const [failures, setFailures] = useState<Record<string, string>>({});

  const setEnabled = useCallback((id: string, enabled: boolean) => {
    setData((list) => list?.map((item) => (item.id === id ? { ...item, enabled } : item)) ?? list);
  }, [setData]);

  async function toggle(id: string, enabled: boolean) {
    setEnabled(id, enabled);
    setBusy((ids) => [...ids, id]);
    setFailures(({ [id]: _, ...others }) => others);
    try {
      const api = await getApi();
      unwrap(await api.PATCH('/workflows/{workflow_id}', {
        params: { path: { workflow_id: id } },
        body: { enabled },
      }));
    } catch (failure) {
      setEnabled(id, !enabled);
      setFailures((all) => ({ ...all, [id]: getErrorCode(failure) }));
    } finally {
      setBusy((ids) => ids.filter((other) => other !== id));
    }
  }

  async function archive(id: string) {
    setBusy((ids) => [...ids, id]);
    setFailures(({ [id]: _, ...others }) => others);
    try {
      const api = await getApi();
      const result = await api.POST('/workflows/{workflow_id}/archive', { params: { path: { workflow_id: id } } });
      if (result.error !== undefined) throw result.error;
      setData((list) => list?.filter((item) => item.id !== id) ?? list);
    } catch (failure) {
      setFailures((all) => ({ ...all, [id]: getErrorCode(failure) }));
    } finally {
      setBusy((ids) => ids.filter((other) => other !== id));
    }
  }

  return { workflows: data, error, loading, reload, toggle, archive, busy, failures };
}
