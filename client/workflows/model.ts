import type { components } from '../api/schema';

export type WorkflowDocument = components['schemas']['WorkflowInput'];
export type Catalogue = components['schemas']['About'];
export type BuilderFieldError = Pick<components['schemas']['FieldError'], 'loc' | 'code'>;
type Reaction = components['schemas']['Reaction'];

export type Variable = components['schemas']['OutputKey'] & {
  nodeId: string;
  nodeName: string;
  reference: string;
  stepNumber?: number;
  branch?: 'then' | 'else';
};

/** Copy only editable fields; API metadata and nested objects must not leak into the draft. */
export function createWorkflowDraft(source?: WorkflowDocument): WorkflowDocument {
  return structuredClone({
    schema_version: 1,
    name: source?.name ?? '',
    enabled: source?.enabled ?? false,
    trigger: source?.trigger ?? { type: '', params: {} },
    steps: source?.steps ?? [],
    condition: source?.condition ?? null,
  });
}

export function nextNodeId(workflow: WorkflowDocument, kind: 'step' | 'condition' = 'step'): string {
  const ids = new Set([
    'trigger',
    ...workflow.steps.map(step => step.id),
    ...(workflow.condition ? [workflow.condition.id] : []),
    ...(workflow.condition?.then ?? []).map(step => step.id),
    ...(workflow.condition?.else ?? []).map(step => step.id),
  ]);
  // A deleted node may still be referenced: reusing its id would silently remap that data.
  const nodes = [workflow.trigger, ...workflow.steps,
    ...(workflow.condition?.then ?? []), ...(workflow.condition?.else ?? [])];
  const values = [
    ...nodes.flatMap(node => Object.values(node.params)),
    workflow.condition?.left, workflow.condition?.right,
  ];
  for (const value of values) {
    if (typeof value !== 'string') continue;
    for (const match of value.matchAll(/\{\{\s*([a-z][a-z0-9_]{0,31})\./g)) ids.add(match[1]);
  }
  let number = 1;
  while (ids.has(`${kind}_${number}`)) number += 1;
  return `${kind}_${number}`;
}

/** Only incomplete structure is checked here. Catalogue and parameter validation stays server-side. */
export function validateWorkflowStructure(workflow: WorkflowDocument): BuilderFieldError[] {
  const errors: BuilderFieldError[] = [];
  if (!workflow.name.trim()) errors.push({ loc: 'name', code: 'missing' });
  else if (workflow.name.length > 100) errors.push({ loc: 'name', code: 'string_too_long' });
  if (!workflow.trigger.type) errors.push({ loc: 'trigger.type', code: 'missing' });
  const reactions = workflow.steps.length
    + (workflow.condition?.then.length ?? 0)
    + (workflow.condition?.else.length ?? 0);
  if (reactions === 0) errors.push({ loc: 'steps', code: 'missing' });
  return errors;
}

/** Match the server's one-path rule: branches never expose their outputs to each other. */
export function availableVariables(
  workflow: WorkflowDocument,
  targetId: string,
  catalogue: Catalogue,
): Variable[] {
  if (targetId === 'trigger') return [];
  const mainIndex = workflow.steps.findIndex(step => step.id === targetId);
  let previous: Reaction[];
  if (mainIndex !== -1) {
    previous = workflow.steps.slice(0, mainIndex);
  } else if (workflow.condition?.id === targetId) {
    previous = workflow.steps;
  } else {
    const branch = [workflow.condition?.then ?? [], workflow.condition?.else ?? []]
      .find(steps => steps.some(step => step.id === targetId));
    if (!branch) return [];
    previous = [...workflow.steps, ...branch.slice(0, branch.findIndex(step => step.id === targetId))];
  }

  const sources = [
    { id: 'trigger', type: workflow.trigger.type, kind: 'actions' as const },
    ...previous.map(step => ({ id: step.id, type: step.type, kind: 'reactions' as const })),
  ];
  return sources.flatMap(source => {
    const definition = catalogue.services
      .flatMap(service => service[source.kind])
      .find(node => node.id === source.type);
    if (!definition) return [];
    const mainIndex = workflow.steps.findIndex(step => step.id === source.id);
    const branch = source.kind === 'reactions' && mainIndex === -1
      ? (workflow.condition?.then.some(step => step.id === source.id) ? 'then' : 'else')
      : undefined;
    const index = branch
      ? workflow.condition?.[branch].findIndex(step => step.id === source.id) ?? -1
      : mainIndex;
    return definition.outputs.map(output => ({
      ...output,
      nodeId: source.id,
      nodeName: definition.name,
      reference: `{{ ${source.id}.${output.key} }}`,
      ...(source.kind === 'reactions' ? { stepNumber: index + 1, branch } : {}),
    }));
  });
}

/** Where a reaction runs: always (the main chain, before the condition), or in one branch. */
export type Placement = 'steps' | 'then' | 'else';

function listAt(workflow: WorkflowDocument, placement: Placement): Reaction[] {
  return placement === 'steps' ? workflow.steps : workflow.condition?.[placement] ?? [];
}

function withList(workflow: WorkflowDocument, placement: Placement, list: Reaction[]): WorkflowDocument {
  if (placement === 'steps') return { ...workflow, steps: list };
  if (!workflow.condition) return workflow;
  return { ...workflow, condition: { ...workflow.condition, [placement]: list } };
}

/**
 * Moves a reaction to the end of another list, with its id: references to it keep pointing to
 * it. A reference that can't see it from its new place is refused by the server on save.
 */
export function moveStep(workflow: WorkflowDocument, id: string, to: Placement): WorkflowDocument {
  const from = (['steps', 'then', 'else'] as const).find(placement => listAt(workflow, placement).some(item => item.id === id));
  if (!from || from === to || (to !== 'steps' && !workflow.condition)) return workflow;
  const moved = listAt(workflow, from).find(item => item.id === id)!;
  const removed = withList(workflow, from, listAt(workflow, from).filter(item => item.id !== id));
  return withList(removed, to, [...listAt(removed, to), moved]);
}

/** Removes the condition but keeps its reactions: they move to the end of the main chain. */
export function removeCondition(workflow: WorkflowDocument): WorkflowDocument {
  const { condition } = workflow;
  if (!condition) return workflow;
  return { ...workflow, steps: [...workflow.steps, ...condition.then, ...condition.else], condition: null };
}
