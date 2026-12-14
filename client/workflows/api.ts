import type { Client } from 'openapi-fetch';
import type { components, paths } from '../api/schema';
import type { WorkflowDocument } from './model';

type Api = Client<paths>;
type Problem = components['schemas']['Problem'];

export class BuilderApiError extends Error {
  readonly code: string;
  readonly status: number;
  readonly fields: Problem['errors'];

  constructor(problem: Problem, status: number) {
    super(problem.code);
    this.name = 'BuilderApiError';
    this.code = problem.code;
    this.status = status;
    this.fields = problem.errors;
  }
}

/** The caller supplies its authenticated API client. Session storage belongs to the login flow. */
export async function loadBuilderData(api: Api, workflowId?: string, signal?: AbortSignal) {
  const [catalogue, connections, workflow] = await Promise.all([
    api.GET('/about.json', { signal }),
    api.GET('/connections', { signal }),
    workflowId
      ? api.GET('/workflows/{workflow_id}', { params: { path: { workflow_id: workflowId } }, signal })
      : undefined,
  ]);
  for (const result of [catalogue, connections, workflow]) {
    if (result?.error) throw new BuilderApiError(result.error, result.response.status);
  }
  if (!catalogue.data || !connections.data || (workflow && !workflow.data)) {
    throw new Error('Unexpected builder response');
  }
  return {
    catalogue: catalogue.data,
    connections: connections.data,
    workflow: workflow?.data ?? null,
  };
}

export async function saveWorkflow(
  api: Api,
  document: WorkflowDocument,
  workflowId?: string,
  signal?: AbortSignal,
) {
  const result = workflowId
    ? await api.PUT('/workflows/{workflow_id}', {
      params: { path: { workflow_id: workflowId } }, body: document, signal,
    })
    : await api.POST('/workflows', { body: document, signal });
  if (result.error) throw new BuilderApiError(result.error, result.response.status);
  if (!result.data) throw new Error('Unexpected workflow response');
  return result.data;
}
