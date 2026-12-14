import { useTranslation } from 'react-i18next';
import { formatDateTime } from '../../runs/format';
import type { WorkflowSummary } from '../../workflows/useWorkflowList';
import Inline from '../layout/Inline';
import MutedText from '../layout/MutedText';
import RunStatusBadge from '../runs/RunStatusBadge';

/** The last run's status and date, or "Never run". */
export default function LastRun({ workflow }: { workflow: WorkflowSummary }) {
  const { t, i18n } = useTranslation();
  const { last_run_status: status, last_run_at: at } = workflow;
  if (!status || !at) return <MutedText>{t('workflows.neverRun')}</MutedText>;
  return (
    <Inline>
      <RunStatusBadge status={status} />
      <MutedText>{formatDateTime(at, i18n.language)}</MutedText>
    </Inline>
  );
}
