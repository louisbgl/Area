import assert from 'node:assert/strict';
import { test } from 'node:test';
import {
  availableVariables, createWorkflowDraft, nextNodeId, validateWorkflowStructure,
} from './model.ts';

const catalogue = {
  version: 1,
  condition_operators: ['equals', 'not_equals', 'contains', 'not_contains'],
  oidc_providers: [],
  services: [{
    id: 'demo', name: 'Demo', description: 'Test service', auth: 'none',
    actions: [{
      id: 'demo.issue', name: 'New issue', description: '', params: {},
      outputs: [
        { key: 'title', type: 'string', description: 'Issue title' },
        { key: 'number', type: 'number', description: 'Issue number' },
      ],
    }],
    reactions: [{
      id: 'demo.send', name: 'Send', description: '', params: {},
      outputs: [{ key: 'id', type: 'string', description: 'Message id' }],
    }],
  }],
};

function step(id) {
  return { id, type: 'demo.send', params: { message: '{{ trigger.title }}' } };
}

function workflow() {
  return {
    schema_version: 1, name: 'Issue alerts', enabled: true,
    trigger: { type: 'demo.issue', params: { repo: 'team/project' } },
    steps: [step('first'), step('second')],
    condition: {
      id: 'check', left: '{{ trigger.title }}', operator: 'contains', right: 'bug',
      then: [step('yes_first'), step('yes_second')],
      else: [step('no_first'), step('no_second')],
    },
  };
}

function sources(document, target) {
  return [...new Set(availableVariables(document, target, catalogue).map(value => value.nodeId))];
}

test('new workflows are incomplete and disabled until configured', () => {
  const document = createWorkflowDraft();
  assert.equal(document.enabled, false);
  assert.deepEqual(validateWorkflowStructure(document), [
    { loc: 'name', code: 'missing' },
    { loc: 'trigger.type', code: 'missing' },
    { loc: 'steps', code: 'missing' },
  ]);
});

test('editing strips API metadata and never changes the loaded workflow', () => {
  const loaded = { ...workflow(), id: 'workflow-id', created_at: 'date', updated_at: 'date' };
  const draft = createWorkflowDraft(loaded);
  assert.deepEqual(draft, workflow());
  draft.trigger.params.repo = 'other/repo';
  draft.steps[0].params.message = 'Edited';
  draft.condition.then[0].params.message = 'Edited branch';
  assert.deepEqual(loaded, { ...workflow(), id: 'workflow-id', created_at: 'date', updated_at: 'date' });
});

test('node ids stay unique across the main chain, condition and both branches', () => {
  const document = workflow();
  document.steps[0].id = 'step_1';
  document.condition.then[0].id = 'step_2';
  document.condition.else[0].id = 'step_3';
  document.condition.id = 'condition_1';
  assert.equal(nextNodeId(document), 'step_4');
  assert.equal(nextNodeId(document, 'condition'), 'condition_2');
});

test('an empty main chain or an empty branch is valid when a reaction exists elsewhere', () => {
  const document = workflow();
  document.steps = [];
  document.condition.else = [];
  assert.deepEqual(validateWorkflowStructure(document), []);
  document.condition.then = [];
  assert.deepEqual(validateWorkflowStructure(document), [{ loc: 'steps', code: 'missing' }]);
});

test('adding a node never reuses a deleted node id still referenced by another field', () => {
  const document = workflow();
  document.steps[0].id = 'step_1';
  document.steps[1].params.message = '{{ step_1.id }}';
  document.steps.shift();
  document.condition.right = '{{ step_2.id }}';
  document.condition.then[0].params.message = '{{ step_3.id }}';
  assert.equal(nextNodeId(document), 'step_4');
});

test('names must be nonempty and no longer than the API limit', () => {
  const document = workflow();
  document.name = ' '.repeat(5);
  assert.deepEqual(validateWorkflowStructure(document), [{ loc: 'name', code: 'missing' }]);
  document.name = 'x'.repeat(101);
  assert.deepEqual(validateWorkflowStructure(document), [{ loc: 'name', code: 'string_too_long' }]);
});

test('the trigger has no available variables; steps only see earlier nodes', () => {
  const document = workflow();
  document.condition = null;
  assert.deepEqual(sources(document, 'trigger'), []);
  assert.deepEqual(sources(document, 'first'), ['trigger']);
  assert.deepEqual(sources(document, 'second'), ['trigger', 'first']);
  assert.deepEqual(sources(document, 'unknown'), []);
});

test('the condition sees the main chain and branches cannot see each other', () => {
  const document = workflow();
  assert.deepEqual(sources(document, 'check'), ['trigger', 'first', 'second']);
  assert.deepEqual(sources(document, 'yes_first'), ['trigger', 'first', 'second']);
  assert.deepEqual(sources(document, 'yes_second'), ['trigger', 'first', 'second', 'yes_first']);
  assert.deepEqual(sources(document, 'no_second'), ['trigger', 'first', 'second', 'no_first']);
});

test('moving and deleting steps immediately changes available references', () => {
  const document = workflow();
  document.steps.reverse();
  assert.deepEqual(sources(document, 'first'), ['trigger', 'second']);
  assert.deepEqual(sources(document, 'second'), ['trigger']);
  document.steps.pop();
  assert.deepEqual(sources(document, 'check'), ['trigger', 'second']);
});

test('picker labels follow visible step numbers after reordering and identify the branch', () => {
  const document = workflow();
  document.steps.reverse();
  const variables = availableVariables(document, 'yes_second', catalogue);
  assert.equal(variables.find(variable => variable.nodeId === 'second').stepNumber, 1);
  assert.equal(variables.find(variable => variable.nodeId === 'first').stepNumber, 2);
  const branchVariable = variables.find(variable => variable.nodeId === 'yes_first');
  assert.equal(branchVariable.stepNumber, 1);
  assert.equal(branchVariable.branch, 'then');
});

test('variables come from declared catalogue outputs with their types and descriptions', () => {
  assert.deepEqual(availableVariables(workflow(), 'first', catalogue), [
    {
      key: 'title', type: 'string', description: 'Issue title', nodeId: 'trigger',
      nodeName: 'New issue', reference: '{{ trigger.title }}',
    },
    {
      key: 'number', type: 'number', description: 'Issue number', nodeId: 'trigger',
      nodeName: 'New issue', reference: '{{ trigger.number }}',
    },
  ]);
});

test('missing definitions and nodes of the wrong kind never offer invented outputs', () => {
  const document = workflow();
  document.trigger.type = 'demo.send';
  document.steps[0].type = 'demo.issue';
  assert.deepEqual(availableVariables(document, 'second', catalogue), []);
  assert.deepEqual(availableVariables(workflow(), 'second', { ...catalogue, services: [] }), []);
});
