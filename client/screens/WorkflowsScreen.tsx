import { useTranslation } from 'react-i18next';
import { Platform } from 'react-native';
import LoadState from '../components/layout/LoadState';
import Page from '../components/layout/Page';
import PageHeader from '../components/layout/PageHeader';
import RefreshButton from '../components/layout/RefreshButton';
import Plus from 'lucide-react-native/icons/plus';
import ButtonLink from '../components/ui/ButtonLink';
import WorkflowList from '../components/workflows/WorkflowList';
import { useWorkflowList } from '../workflows/useWorkflowList';

export default function WorkflowsScreen() {
  const { t } = useTranslation();
  const { workflows, error, loading, reload, toggle, archive, busy, failures } = useWorkflowList();
  return (
    <Page>
      <PageHeader title={t('workflows.title')}>
        {Platform.OS === 'web' && <ButtonLink href="/workflows/builder" icon={Plus}>{t('builder.title')}</ButtonLink>}
        <RefreshButton onPress={reload} />
      </PageHeader>
      <LoadState loading={loading} error={error} onRetry={reload} />
      {workflows && !error && (
        <WorkflowList workflows={workflows} busy={busy} failures={failures} onToggle={toggle} onArchive={(id) => void archive(id)} />
      )}
    </Page>
  );
}
