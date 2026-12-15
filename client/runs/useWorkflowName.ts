import { useCallback } from 'react';
import { useLoad, type Api } from '../api/useLoad';

/** The workflow's name, for a title. `null` while loading, or if it can't be read: the page works without it. */
export function useWorkflowName(workflowId: string) {
  const load = useCallback(async (api: Api, signal: AbortSignal) => {
    const result = await api.GET('/workflows/{workflow_id}', {
      params: { path: { workflow_id: workflowId } },
      signal,
    });
    return result.data?.name ?? null;
  }, [workflowId]);
  return useLoad(load).data;
}
