import ArrowDown from 'lucide-react-native/icons/arrow-down';
import ArrowUp from 'lucide-react-native/icons/arrow-up';
import Plus from 'lucide-react-native/icons/plus';
import Trash2 from 'lucide-react-native/icons/trash-2';
import { useTranslation } from 'react-i18next';
import type { BuilderFieldError, Catalogue, Placement, WorkflowDocument } from './model';
import { availableVariables, nextNodeId } from './model';
import NodeEditor from './NodeEditor.web';
import PlacementMenu from './PlacementMenu.web';

type Props = {
  steps: WorkflowDocument['steps'];
  loc: string;
  workflow: WorkflowDocument;
  catalogue: Catalogue;
  connected: string[];
  errors: BuilderFieldError[];
  onChange: (steps: WorkflowDocument['steps']) => void;
  /** Where this list runs. With a condition, each card can move to another list. */
  placement: Placement;
  onMove: (id: string, to: Placement) => void;
};

export default function ReactionList({ steps, loc, workflow, catalogue, connected, errors, onChange, placement, onMove }: Props) {
  const { t } = useTranslation();
  const definitions = catalogue.services.flatMap(service => service.reactions);

  function move(index: number, offset: number) {
    const reordered = [...steps];
    [reordered[index], reordered[index + offset]] = [reordered[index + offset], reordered[index]];
    onChange(reordered);
  }

  return <div className="builder-reactions">
    {steps.map((step, index) => <section key={step.id} className="builder-action-card" aria-label={t('builder.reactionNumber', { number: index + 1 })}>
      <div className="builder-action-heading">
        <h3><span className="builder-action-number">{index + 1}</span>
          {t(`builder.nodes.${step.type}`, { defaultValue: definitions.find(definition => definition.id === step.type)?.name ?? t('builder.newReaction') })}</h3>
        <div className="builder-action-tools">
          {workflow.condition && <PlacementMenu placement={placement} reaction={index + 1} onMove={to => onMove(step.id, to)} />}
          <button type="button" className="builder-icon-button" disabled={index === 0}
            aria-label={t('builder.moveUp', { number: index + 1 })} onClick={() => move(index, -1)}><ArrowUp size={16} aria-hidden /></button>
          <button type="button" className="builder-icon-button" disabled={index === steps.length - 1}
            aria-label={t('builder.moveDown', { number: index + 1 })} onClick={() => move(index, 1)}><ArrowDown size={16} aria-hidden /></button>
          <button type="button" className="builder-icon-button" aria-label={t('builder.removeReaction', { number: index + 1 })}
            onClick={() => onChange(steps.filter(item => item.id !== step.id))}><Trash2 size={16} aria-hidden /></button>
        </div>
      </div>
      <NodeEditor node={step} kind="reactions" loc={`${loc}.${index}`} catalogue={catalogue}
        connected={connected} errors={errors} variables={availableVariables(workflow, step.id, catalogue)}
        onChange={next => onChange(steps.map(item => item.id === step.id ? { ...item, ...next } : item))} />
    </section>)}
    <button type="button" className="builder-add-button" disabled={definitions.length === 0}
      onClick={() => onChange([...steps, { id: nextNodeId(workflow), type: '', params: {} }])}>
      <Plus size={16} aria-hidden />{t('builder.addReaction')}
    </button>
    {definitions.length === 0 && <p className="builder-muted">{t('builder.noReactions')}</p>}
  </div>;
}
