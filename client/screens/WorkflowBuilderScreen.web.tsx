import { Stack, useLocalSearchParams, usePreventRemove, useRouter, useTheme } from 'expo-router';
import Check from 'lucide-react-native/icons/check';
import GitBranch from 'lucide-react-native/icons/git-branch';
import Plus from 'lucide-react-native/icons/plus';
import RotateCw from 'lucide-react-native/icons/rotate-cw';
import Trash2 from 'lucide-react-native/icons/trash-2';
import { useEffect, useRef, useState } from 'react';
import type { CSSProperties, FormEvent } from 'react';
import { useTranslation } from 'react-i18next';
import ApiErrorNotice from '../components/ApiErrorNotice';
import PageHeader from '../components/layout/PageHeader';
import IconButton from '../components/ui/IconButton';
import Switch from '../components/ui/Switch';
import { errorColors, uiColors } from '../theme';
import { fonts } from '../typography';
import { availableVariables, moveStep, nextNodeId, removeCondition } from '../workflows/model';
import type { Placement, WorkflowDocument } from '../workflows/model';
import NodeEditor from '../workflows/NodeEditor.web';
import ParameterInput, { FieldError } from '../workflows/ParameterInput.web';
import ReactionList from '../workflows/ReactionList.web';
import SelectMenu from '../workflows/SelectMenu.web';
import { useWorkflowBuilder } from '../workflows/useWorkflowBuilder';
import './WorkflowBuilderScreen.css';

const comparisonSymbols = { equals: '=', not_equals: '≠', contains: '⊃', not_contains: '⊅' };

export default function WorkflowBuilderScreen() {
  const { id } = useLocalSearchParams<{ id?: string }>();
  const workflowId = typeof id === 'string' ? id : undefined;
  const builder = useWorkflowBuilder(workflowId);
  const { document: workflow, data } = builder;
  const { t } = useTranslation();
  const theme = useTheme();
  const router = useRouter();
  const form = useRef<HTMLFormElement>(null);
  const [allowLeave, setAllowLeave] = useState(false);

  usePreventRemove((builder.dirty || builder.saving) && !allowLeave, ({ repeat }) => {
    if (!builder.saving && window.confirm(t('builder.leaveWarning'))) {
      setAllowLeave(true);
      repeat();
    }
  });

  useEffect(() => {
    if (!builder.dirty && !builder.saving) return;
    function beforeUnload(event: BeforeUnloadEvent) {
      event.preventDefault();
      event.returnValue = '';
    }
    window.addEventListener('beforeunload', beforeUnload);
    return () => window.removeEventListener('beforeunload', beforeUnload);
  }, [builder.dirty, builder.saving]);

  useEffect(() => {
    const first = builder.fields[0];
    if (!first) return;
    const input = Array.from(form.current?.querySelectorAll<HTMLElement>('[data-field-loc]') ?? [])
      .find(element => element.dataset.fieldLoc === first.loc);
    input?.focus();
    input?.scrollIntoView({ behavior: 'smooth', block: 'center' });
  }, [builder.fields]);

  async function save(event: FormEvent) {
    event.preventDefault();
    const savedId = await builder.save();
    if (savedId && savedId !== workflowId) router.setParams({ id: savedId });
  }

  const style = {
    '--builder-bg': theme.colors.background,
    '--builder-card': theme.colors.card,
    '--builder-text': theme.colors.text,
    '--builder-border': theme.colors.border,
    '--builder-primary': theme.colors.primary,
    '--builder-muted': uiColors[theme.dark ? 'dark' : 'light'].muted,
    '--builder-error': errorColors[theme.dark ? 'dark' : 'light'].accent,
    '--builder-font': fonts.regular,
    '--builder-heading': fonts.bold,
    '--builder-semibold': fonts.semibold,
  } as CSSProperties;
  const title = t(workflowId ? 'builder.editTitle' : 'builder.title');

  const heading = <header className="builder-heading"><PageHeader title={title} back="/workflows">
    <IconButton icon={RotateCw} label={t('builder.refreshServices')} onPress={builder.reload} disabled={builder.loading} />
  </PageHeader></header>;

  if (!data) return <main className="area-builder" style={style}><div className="builder-page">{heading}
    {builder.loading ? <p role="status">{t('builder.loading')}</p>
      : builder.error ? <ApiErrorNotice code={builder.error} onRetry={builder.reload} /> : null}
  </div></main>;

  const connected = data.connections.map(connection => connection.service);
  const condition = workflow.condition;
  const conditionVariables = condition ? availableVariables(workflow, condition.id, data.catalogue) : [];

  function move(id: string, to: Placement) {
    builder.change(moveStep(workflow, id, to));
  }

  function changeCondition(patch: Partial<NonNullable<WorkflowDocument['condition']>>) {
    if (workflow.condition) builder.change({ ...workflow, condition: { ...workflow.condition, ...patch } });
  }

  return <main className="area-builder" style={style}>
    <Stack.Screen options={{ title }} />
    <div className="builder-page">{heading}
      <form ref={form} onSubmit={save} noValidate aria-busy={builder.saving}>
        <fieldset disabled={builder.saving || builder.loading}>
          <div className="builder-field builder-name">
            <label htmlFor="workflow-name">{t('builder.name')}</label>
            <input id="workflow-name" data-field-loc="name" maxLength={100} value={workflow.name}
              placeholder={t('builder.namePlaceholder')} aria-invalid={builder.fields.some(error => error.loc === 'name')}
              aria-describedby={builder.fields.some(error => error.loc === 'name') ? 'error-name' : undefined}
              onChange={event => builder.change({ ...workflow, name: event.target.value })} />
            <FieldError loc="name" errors={builder.fields} />
          </div>

          <section className="builder-section" aria-labelledby="builder-trigger-title">
            <h2 id="builder-trigger-title"><span className="builder-section-number">1</span>{t('builder.when')}</h2>
            <div className="builder-panel"><NodeEditor node={workflow.trigger} kind="actions" loc="trigger" catalogue={data.catalogue}
              connected={connected} errors={builder.fields} variables={[]}
              onChange={trigger => builder.change({ ...workflow, trigger })} /></div>
          </section>

          <section className="builder-section" aria-labelledby="builder-reactions-title">
            <h2 id="builder-reactions-title"><span className="builder-section-number">2</span>{t(condition ? 'builder.thenAlways' : 'builder.then')}</h2>
            <p className="builder-muted">{t(condition ? 'builder.thenAlwaysHint' : 'builder.thenHint')}</p>
            <div tabIndex={-1} data-field-loc="steps"><FieldError loc="steps" errors={builder.fields} /></div>
            <ReactionList steps={workflow.steps} loc="steps" workflow={workflow} catalogue={data.catalogue}
              connected={connected} errors={builder.fields} onChange={steps => builder.change({ ...workflow, steps })}
              placement="steps" onMove={move} />
          </section>

          <section className="builder-section" aria-labelledby="builder-condition-title">
            <h2 id="builder-condition-title"><span className="builder-section-number">3</span>{t('builder.condition')}<span className="builder-optional">{t('builder.optional')}</span></h2>
            <p className="builder-muted">{t('builder.conditionHint')}</p>
            {condition ? <>
              <div className="builder-panel">
                <div className="builder-condition-heading"><GitBranch size={19} aria-hidden />
                  <span>{t('builder.compare')}</span><button type="button" className="builder-icon-button"
                    aria-label={t('builder.removeCondition')} title={t('builder.removeCondition')} onClick={() => builder.change(removeCondition(workflow))}><Trash2 size={16} aria-hidden /></button></div>
                <div className="builder-condition-fields">
                  <ParameterInput field={{ name: 'left', label: t('builder.left'), description: '', required: true, type: 'string' }}
                    loc="condition.left" value={condition.left} variables={conditionVariables} errors={builder.fields}
                    onChange={left => changeCondition({ left: String(left ?? '') })} />
                  <div className="builder-field"><label htmlFor="condition-operator">{t('builder.comparison')}</label>
                    <SelectMenu id="condition-operator" label={t('builder.comparison')} fieldLoc="condition.operator"
                      value={condition.operator} invalid={builder.fields.some(error => error.loc === 'condition.operator')}
                      errorId={builder.fields.some(error => error.loc === 'condition.operator') ? 'error-condition.operator' : undefined}
                      options={data.catalogue.condition_operators.map(operator => ({ value: operator,
                        label: t(`builder.operators.${operator}`),
                        icon: <span className="builder-operator-symbol" aria-hidden>{comparisonSymbols[operator]}</span>,
                      }))}
                      onChange={operator => changeCondition({ operator: operator as typeof condition.operator })} />
                    <FieldError loc="condition.operator" errors={builder.fields} />
                  </div>
                  <ParameterInput field={{ name: 'right', label: t('builder.right'), description: '', required: true, type: 'string' }}
                    loc="condition.right" value={condition.right} variables={conditionVariables} errors={builder.fields}
                    onChange={right => changeCondition({ right: String(right ?? '') })} />
                </div>
              </div>
              <div className="builder-branches">{(['then', 'else'] as const).map(branch => <section key={branch} className="builder-branch" aria-label={t(`builder.branches.${branch}`)}>
                <h3>{t(`builder.branches.${branch}`)}</h3>
                <ReactionList steps={condition[branch]} loc={`condition.${branch}`} workflow={workflow} catalogue={data.catalogue}
                  connected={connected} errors={builder.fields} onChange={steps => changeCondition({ [branch]: steps })}
                  placement={branch} onMove={move} />
                {condition[branch].length === 0 && <p className="builder-muted">{t('builder.branchEnds')}</p>}
              </section>)}</div>
            </> : <button type="button" className="builder-add-button" disabled={data.catalogue.condition_operators.length === 0}
              onClick={() => builder.change({ ...workflow, condition: {
                id: nextNodeId(workflow, 'condition'), left: '', operator: data.catalogue.condition_operators[0], right: '', then: [], else: [],
              } })}><Plus size={16} aria-hidden />{t('builder.addCondition')}</button>}
          </section>

          {builder.fields.length > 0 && <p className="builder-field-error" role="alert">{t('builder.checkFields')}</p>}
          {builder.error && <ApiErrorNotice code={builder.error} />}
          <footer className="builder-save-bar">
            <div className="builder-enable"><Switch value={workflow.enabled} label={t('builder.enable')} disabled={builder.saving}
              onValueChange={enabled => builder.change({ ...workflow, enabled })} /><span aria-hidden>{t('builder.enable')}</span></div>
            <span className="builder-save-state" role="status" aria-live="polite">{builder.saved
              ? <><Check size={16} aria-hidden />{t('builder.saved')}</>
              : builder.dirty ? t('builder.unsaved') : ''}</span>
            <button type="submit" className="builder-primary-button">{t(builder.saving ? 'builder.saving' : 'builder.save')}</button>
          </footer>
        </fieldset>
      </form>
    </div>
  </main>;
}
