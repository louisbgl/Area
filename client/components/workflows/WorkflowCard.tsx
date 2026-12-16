import { useTranslation } from 'react-i18next';
import { Platform, StyleSheet } from 'react-native';
import { space } from '../../tokens';
import History from 'lucide-react-native/icons/history';
import Pencil from 'lucide-react-native/icons/pencil';
import type { WorkflowSummary } from '../../workflows/useWorkflowList';
import { useNodeName } from '../../workflows/useNodeName';
import FormProblem from '../form/FormProblem';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../ui/Card';
import ButtonLink from '../ui/ButtonLink';
import WorkflowFooter from './WorkflowFooter';
import EnabledSwitch from './EnabledSwitch';
import LastRun from './LastRun';

type Props = {
  workflow: WorkflowSummary;
  busy: boolean;
  failure: string | undefined;
  onToggle: (enabled: boolean) => void;
  onArchive: () => void;
};

/** One workflow: what starts it, on or off, its last run, where to go from there, and archive. */
export default function WorkflowCard({ workflow, busy, failure, onToggle, onArchive }: Props) {
  const { t } = useTranslation();
  const nodeName = useNodeName();
  return (
    <Card style={styles.card}>
      <CardHeader>
        <CardTitle>{workflow.name}</CardTitle>
        <CardDescription>{t('workflows.startsWhen', { trigger: nodeName(workflow.trigger_type) })}</CardDescription>
      </CardHeader>
      <CardContent style={styles.content}>
        <EnabledSwitch name={workflow.name} enabled={workflow.enabled} busy={busy} onChange={onToggle} />
        <FormProblem code={failure ?? null} />
        <LastRun workflow={workflow} />
      </CardContent>
      <WorkflowFooter name={workflow.name} busy={busy} onArchive={onArchive}>
        <ButtonLink href={`/workflows/runs?id=${workflow.id}`} variant="outline" icon={History}>
          {t('workflows.runs')}
        </ButtonLink>
        {/* The builder is web only (#105) */}
        {Platform.OS === 'web' && (
          <ButtonLink href={`/workflows/builder?id=${workflow.id}`} variant="outline" icon={Pencil}>
            {t('workflows.edit')}
          </ButtonLink>
        )}
      </WorkflowFooter>
    </Card>
  );
}

const styles = StyleSheet.create({
  card: { padding: space.lg, gap: space.md },
  content: { gap: space.sm },
});
