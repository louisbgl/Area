import type { components } from '../api/schema';

type NodeType = components['schemas']['NodeType'];
export type ParamValue = components['schemas']['Reaction']['params'][string];
type Schema = Record<string, unknown>;

export type ParameterField = {
  name: string;
  label: string;
  description: string;
  required: boolean;
  type: 'string' | 'number' | 'integer' | 'boolean' | 'unsupported';
  choices?: ParamValue[];
  defaultValue?: ParamValue;
};

function object(value: unknown): Schema {
  return value !== null && typeof value === 'object' && !Array.isArray(value)
    ? value as Schema : {};
}

function scalar(value: unknown): value is ParamValue {
  return ['string', 'number', 'boolean'].includes(typeof value);
}

/** Pydantic's scalar schemas, including nullable fields and local enum definitions. */
export function parameterFields(node: NodeType): ParameterField[] {
  const root = node.params;
  function resolve(value: unknown, depth = 0): Schema {
    const schema = object(value);
    if (typeof schema.$ref !== 'string' || !schema.$ref.startsWith('#/') || depth > 5) return schema;
    const parts = schema.$ref.slice(2).split('/').map(part => part.replace(/~1/g, '/').replace(/~0/g, '~'));
    let target: unknown = root;
    for (const part of parts) target = object(target)[part];
    return { ...resolve(target, depth + 1), ...Object.fromEntries(Object.entries(schema).filter(([key]) => key !== '$ref')) };
  }
  return Object.entries(object(root.properties)).map(([name, property]) => {
    const original = resolve(property);
    const alternatives = original.anyOf ?? original.oneOf;
    const schema = Array.isArray(alternatives)
      ? { ...resolve(alternatives.find(value => resolve(value).type !== 'null')), ...original }
      : original;
    const choices = Array.isArray(schema.enum) ? schema.enum.filter(scalar)
      : scalar(schema.const) ? [schema.const] : undefined;
    const type = schema.type ?? (choices?.length ? typeof choices[0] : undefined);
    return {
      name,
      label: typeof schema.title === 'string' ? schema.title : name,
      description: typeof schema.description === 'string' ? schema.description : '',
      required: Array.isArray(root.required) && root.required.includes(name),
      type: type === 'string' || type === 'number' || type === 'integer' || type === 'boolean'
        ? type : 'unsupported',
      choices,
      defaultValue: scalar(original.default) ? original.default : undefined,
    };
  });
}

export function parameterDefaults(node: NodeType): Record<string, ParamValue> {
  return Object.fromEntries(parameterFields(node)
    .filter(field => field.type !== 'unsupported' && field.defaultValue !== undefined)
    .map(field => [field.name, field.defaultValue as ParamValue]));
}

export function insertReference(value: ParamValue | undefined, reference: string, start?: number, end?: number): string {
  const text = typeof value === 'string' ? value : '';
  const from = Math.max(0, Math.min(start ?? text.length, text.length));
  const to = Math.max(from, Math.min(end ?? from, text.length));
  return text.slice(0, from) + reference + text.slice(to);
}
