import type { components } from '../api/schema';

type Workflow = components['schemas']['Workflow'];

/** A step's node: the trigger or a reaction (with its catalogue type, like `ntfy.send`), or the condition. */
export type NodeKind = { role: 'trigger' | 'reaction'; type: string } | { role: 'condition' };

/**
 * Node id to what it is, from the workflow as it is now. The API only gives a step's
 * `node_id`: a node deleted since the run is missing, and the page shows the raw id.
 */
export function nodeKinds(workflow: Workflow | null): Map<string, NodeKind> {
  const kinds = new Map<string, NodeKind>();
  if (!workflow) return kinds;
  const { condition } = workflow;
  // The engine saves the trigger as the run's first step, under the id `trigger`
  kinds.set('trigger', { role: 'trigger', type: workflow.trigger.type });
  for (const step of [...workflow.steps, ...(condition?.then ?? []), ...(condition?.else ?? [])]) {
    kinds.set(step.id, { role: 'reaction', type: step.type });
  }
  if (condition) kinds.set(condition.id, { role: 'condition' });
  return kinds;
}
