import { useTranslation } from 'react-i18next';
import Page from '../components/layout/Page';
import PageHeader from '../components/layout/PageHeader';
import MutedText from '../components/layout/MutedText';
import { Card, CardDescription, CardTitle } from '../components/ui/Card';
import TextLink from '../components/ui/TextLink';

export default function HomeScreen() {
  const { t } = useTranslation();
  return (
    <Page>
      <PageHeader title={t('home.welcome')} />
      <MutedText>{t('home.intro')}</MutedText>
      <Card>
        <CardTitle>{t('workflows.title')}</CardTitle>
        <CardDescription>{t('home.workflowsDescription')}</CardDescription>
        <TextLink href="/workflows">{t('home.openWorkflows')}</TextLink>
      </Card>
      <Card>
        <CardTitle>{t('services.title')}</CardTitle>
        <CardDescription>{t('home.servicesDescription')}</CardDescription>
        <TextLink href="/services">{t('home.openServices')}</TextLink>
      </Card>
      <Card>
        <CardTitle>{t('builder.title')}</CardTitle>
        <CardDescription>{t('home.createDescription')}</CardDescription>
        <TextLink href="/workflows/builder">{t('home.startBuilding')}</TextLink>
      </Card>
    </Page>
  );
}
