import { useCallback } from 'react';
import { unwrap } from '../api/unwrap';
import { useLoad, type Api } from '../api/useLoad';

/** One run, and its workflow as it is now to name the steps (`null` if it was deleted since). */
export function useRun(runId: string) {
  const load = useCallback(async (api: Api, signal: AbortSignal) => {
    const run = unwrap(await api.GET('/runs/{run_id}', { params: { path: { run_id: runId } }, signal }));
    const workflow = await api.GET('/workflows/{workflow_id}', {
      params: { path: { workflow_id: run.workflow_id } },
      signal,
    });
    return { run, workflow: workflow.data ?? null };
  }, [runId]);
  return useLoad(load);
}
