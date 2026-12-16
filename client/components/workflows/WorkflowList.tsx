import { useTranslation } from 'react-i18next';
import type { WorkflowSummary } from '../../workflows/useWorkflowList';
import MutedText from '../layout/MutedText';
import WorkflowCard from './WorkflowCard';

type Props = {
  workflows: WorkflowSummary[];
  /** Ids whose switch is waiting for the server. */
  busy: string[];
  /** Error code by id, when the server refused a switch. */
  failures: Record<string, string>;
  onToggle: (id: string, enabled: boolean) => void;
  onArchive: (id: string) => void;
};

/** Every workflow of the user, or a line saying there are none yet. */
export default function WorkflowList({ workflows, busy, failures, onToggle, onArchive }: Props) {
  const { t } = useTranslation();
  if (workflows.length === 0) return <MutedText>{t('workflows.empty')}</MutedText>;
  return workflows.map((workflow) => (
    <WorkflowCard
      key={workflow.id}
      workflow={workflow}
      busy={busy.includes(workflow.id)}
      failure={failures[workflow.id]}
      onToggle={(enabled) => onToggle(workflow.id, enabled)}
      onArchive={() => onArchive(workflow.id)}
    />
  ));
}
