import { useRef } from 'react';
import { useTranslation } from 'react-i18next';
import type { BuilderFieldError, Variable } from './model';
import { insertReference } from './parameters';
import SelectMenu from './SelectMenu.web';
import type { ParameterField, ParamValue } from './parameters';

export function FieldError({ loc, errors }: { loc: string; errors: BuilderFieldError[] }) {
  const { t } = useTranslation();
  const error = errors.find(error => error.loc === loc);
  return error ? <span id={`error-${loc}`} className="builder-field-error" role="alert">
    {t(`builder.errors.${error.code}`, { defaultValue: t('builder.errors.invalid') })}
  </span> : null;
}

type Props = {
  field: ParameterField;
  loc: string;
  value: ParamValue | undefined;
  variables: Variable[];
  errors: BuilderFieldError[];
  onChange: (value: ParamValue | undefined) => void;
};

export default function ParameterInput({ field, loc, value, variables, errors, onChange }: Props) {
  const { t } = useTranslation();
  const input = useRef<HTMLInputElement | HTMLTextAreaElement | null>(null);
  const hasReference = typeof value === 'string' && value.includes('{{');
  const invalid = errors.some(error => error.loc === loc);
  const id = `field-${loc}`;
  const attributes = {
    id, 'data-field-loc': loc, 'aria-invalid': invalid,
    'aria-describedby': invalid ? `error-${loc}` : undefined,
  };

  function insert(reference: string) {
    if (!reference) return;
    const position = input.current?.selectionStart ?? undefined;
    const end = input.current?.selectionEnd ?? undefined;
    onChange(insertReference(value, reference, position, end));
    requestAnimationFrame(() => {
      input.current?.focus();
      const next = (position ?? (typeof value === 'string' ? value.length : 0)) + reference.length;
      input.current?.setSelectionRange(next, next);
    });
  }

  const multiline = field.name === 'message' || field.name === 'body'
    || (typeof value === 'string' && value.includes('\n'));

  return <div className={`builder-field${multiline ? ' builder-field-wide' : ''}`}>
    <div className="builder-field-heading"><label htmlFor={id}>{field.label}{field.required && <span aria-label={t('builder.required')}> *</span>}</label>
    {variables.length > 0 && !field.choices && field.type !== 'unsupported' && field.type !== 'boolean' && <SelectMenu
      compact label={t('builder.insertInto', { field: field.label })} placeholder={t('builder.insertData')}
      value="" onChange={insert} options={variables.map(variable => ({
        value: variable.reference,
        label: t(`builder.outputs.${variable.key}`, { defaultValue: variable.key }),
        hint: t(`builder.valueTypes.${variable.type}`, { defaultValue: variable.type }),
        group: [
          ...(variable.branch ? [t(`builder.branches.${variable.branch}`)] : []),
          variable.nodeId === 'trigger' ? t('builder.trigger') : `${t('builder.step')} ${variable.stepNumber}`,
        ].join(' · '),
      }))} />}
    </div>
    {field.type === 'unsupported' ? <p className="builder-field-error" role="alert">{t('builder.unsupportedField')}</p>
      : field.choices && !hasReference ? <SelectMenu id={id} fieldLoc={loc} label={field.label}
        invalid={invalid} errorId={invalid ? `error-${loc}` : undefined}
        value={value === undefined ? '' : String(field.choices.findIndex(choice => choice === value))}
        placeholder={t(field.required ? 'builder.choose' : 'builder.default')}
        options={[
          ...(!field.required ? [{ value: '', label: t('builder.default') }] : []),
          ...(value !== undefined && !field.choices.includes(value) ? [{ value: '-1', label: String(value) }] : []),
          ...field.choices.map((choice, index) => ({ value: String(index), label: String(choice) })),
        ]}
        onChange={selected => onChange(selected === '' ? undefined : field.choices?.[Number(selected)])} />
        : field.type === 'boolean' && !hasReference ? <SelectMenu id={id} fieldLoc={loc} label={field.label}
          invalid={invalid} errorId={invalid ? `error-${loc}` : undefined}
          value={value === undefined ? '' : String(value)}
          options={[
            ...(!field.required ? [{ value: '', label: t('builder.default') }] : []),
            { value: 'true', label: t('builder.yes') }, { value: 'false', label: t('builder.no') },
          ]} onChange={selected => onChange(selected === '' ? undefined : selected === 'true')} />
          : field.type === 'string' || hasReference ? (multiline
            ? <textarea {...attributes} rows={1}
              ref={element => { input.current = element; }} value={String(value ?? '')}
              onChange={event => onChange(event.target.value === '' && !field.required ? undefined : event.target.value)} />
            : <input {...attributes} type="text"
              ref={element => { input.current = element; }} value={String(value ?? '')}
              onChange={event => onChange(event.target.value === '' && !field.required ? undefined : event.target.value)} />)
            : <input {...attributes} type="number" step={field.type === 'integer' ? 1 : 'any'}
              value={String(value ?? '')} onChange={event => onChange(event.target.value === '' ? undefined : Number(event.target.value))} />}
    <FieldError loc={loc} errors={errors} />
  </div>;
}
