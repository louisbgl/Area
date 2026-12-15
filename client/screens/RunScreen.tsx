import { useLocalSearchParams } from 'expo-router';
import { useTranslation } from 'react-i18next';
import LoadState from '../components/layout/LoadState';
import Page from '../components/layout/Page';
import PageHeader from '../components/layout/PageHeader';
import RefreshButton from '../components/layout/RefreshButton';
import RunOverview from '../components/runs/RunOverview';
import StepCard from '../components/runs/StepCard';
import { nodeKinds } from '../runs/nodes';
import { useRun } from '../runs/useRun';

export default function RunScreen() {
  const { t } = useTranslation();
  const { id } = useLocalSearchParams<{ id: string }>();
  const { data, error, loading, reload } = useRun(id);
  const kinds = nodeKinds(data?.workflow ?? null);
  return (
    <Page>
      <PageHeader
        title={t('runs.detailsTitle')}
        back={data ? `/workflows/runs?id=${data.run.workflow_id}` : '/workflows'}
      >
        <RefreshButton onPress={reload} />
      </PageHeader>
      <LoadState loading={loading} error={error} onRetry={reload} />
      {data && !error && (
        <>
          <RunOverview run={data.run} workflow={data.workflow} />
          {data.run.steps.map((step) => (
            <StepCard key={step.node_id} step={step} kind={kinds.get(step.node_id)} />
          ))}
        </>
      )}
    </Page>
  );
}
