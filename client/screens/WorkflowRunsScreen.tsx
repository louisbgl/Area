import { useLocalSearchParams } from 'expo-router';
import { useTranslation } from 'react-i18next';
import LoadState from '../components/layout/LoadState';
import Page from '../components/layout/Page';
import PageHeader from '../components/layout/PageHeader';
import RefreshButton from '../components/layout/RefreshButton';
import RunList from '../components/runs/RunList';
import { useRunHistory } from '../runs/useRunHistory';
import { useWorkflowName } from '../runs/useWorkflowName';

export default function WorkflowRunsScreen() {
  const { t } = useTranslation();
  const { id } = useLocalSearchParams<{ id: string }>();
  const { page, error, loading, reload, loadMore, moreBusy, moreError } = useRunHistory(id);
  const name = useWorkflowName(id);
  return (
    <Page>
      <PageHeader title={name ? t('runs.titleFor', { name }) : t('runs.title')} back="/workflows">
        <RefreshButton onPress={reload} />
      </PageHeader>
      <LoadState loading={loading} error={error} onRetry={reload} />
      {page && !error && (
        <RunList page={page} onLoadMore={loadMore} moreBusy={moreBusy} moreError={moreError} />
      )}
    </Page>
  );
}
