import { useTranslation } from 'react-i18next';
import ApiErrorNotice from '../components/ApiErrorNotice';
import SuccessNotice from '../components/SuccessNotice';
import LoadState from '../components/layout/LoadState';
import MutedText from '../components/layout/MutedText';
import Page from '../components/layout/Page';
import PageHeader from '../components/layout/PageHeader';
import RefreshButton from '../components/layout/RefreshButton';
import ServiceCard from '../components/connections/ServiceCard';
import { useServices } from '../connections/useServices';

export default function ServicesScreen() {
  const { t } = useTranslation();
  const { data, error, loading, reload, busy, connectionError, notice, connect, disconnect } = useServices();
  return (
    <Page>
      <PageHeader title={t('services.title')}><RefreshButton onPress={reload} /></PageHeader>
      <LoadState loading={loading} error={error} onRetry={reload} />
      {connectionError && <ApiErrorNotice code={connectionError} />}
      {notice && <SuccessNotice message={t(`services.${notice}`)} />}
      {data && !error && data.services.length === 0 && <MutedText>{t('services.empty')}</MutedText>}
      {data && !error && data.services.map((service) => (
        <ServiceCard
          key={service.id}
          service={service}
          connection={data.connections.find((item) => item.service === service.id)}
          busy={busy === service.id}
          disabled={busy !== null}
          onConnect={() => void connect(service.id)}
          onDisconnect={() => void disconnect(service.id)}
        />
      ))}
    </Page>
  );
}
