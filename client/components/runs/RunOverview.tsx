import { useTranslation } from 'react-i18next';
import type { components } from '../../api/schema';
import { formatDateTime, formatDuration } from '../../runs/format';
import MutedText from '../layout/MutedText';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../ui/Card';
import ErrorText from './ErrorText';
import RunStatusBadge from './RunStatusBadge';

type Props = {
  run: components['schemas']['Run'];
  workflow: components['schemas']['Workflow'] | null;
};

/** The run as a whole: which workflow, when, how long, which branch, and why it failed. */
export default function RunOverview({ run, workflow }: Props) {
  const { t, i18n } = useTranslation();
  const duration = formatDuration(run.started_at, run.finished_at);
  return (
    <Card>
      <CardHeader>
        <CardTitle>{workflow?.name ?? t('runs.deletedWorkflow')}</CardTitle>
        <CardDescription>{formatDateTime(run.created_at, i18n.language)}</CardDescription>
        <RunStatusBadge status={run.status} />
      </CardHeader>
      <CardContent>
        {duration && <MutedText>{t('runs.duration', { duration })}</MutedText>}
        {run.branch && <MutedText>{t(`runs.branch.${run.branch}`)}</MutedText>}
        {run.error && <ErrorText>{run.error}</ErrorText>}
      </CardContent>
    </Card>
  );
}
