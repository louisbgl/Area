import { useTranslation } from 'react-i18next';
import { Platform } from 'react-native';
import type { WorkflowSummary } from '../../workflows/useWorkflowList';
import { useNodeName } from '../../workflows/useNodeName';
import FormProblem from '../form/FormProblem';
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from '../ui/Card';
import TextLink from '../ui/TextLink';
import EnabledSwitch from './EnabledSwitch';
import LastRun from './LastRun';

type Props = {
  workflow: WorkflowSummary;
  busy: boolean;
  failure: string | undefined;
  onToggle: (enabled: boolean) => void;
};

/** One workflow: what starts it, on or off, its last run, and where to go from there. */
export default function WorkflowCard({ workflow, busy, failure, onToggle }: Props) {
  const { t } = useTranslation();
  const nodeName = useNodeName();
  return (
    <Card>
      <CardHeader>
        <CardTitle>{workflow.name}</CardTitle>
        <CardDescription>{t('workflows.startsWhen', { trigger: nodeName(workflow.trigger_type) })}</CardDescription>
      </CardHeader>
      <CardContent>
        <EnabledSwitch name={workflow.name} enabled={workflow.enabled} busy={busy} onChange={onToggle} />
        <FormProblem code={failure ?? null} />
        <LastRun workflow={workflow} />
      </CardContent>
      <CardFooter>
        <TextLink href={`/workflows/runs?id=${workflow.id}`}>{t('workflows.runs')}</TextLink>
        {/* The builder is web only (#105) */}
        {Platform.OS === 'web' && (
          <TextLink href={`/workflows/builder?id=${workflow.id}`}>{t('workflows.edit')}</TextLink>
        )}
      </CardFooter>
    </Card>
  );
}
